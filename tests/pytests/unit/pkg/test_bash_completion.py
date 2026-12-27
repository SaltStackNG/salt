"""
Tests for the bash completion shared by the Debian and RPM packages,
pkg/common/salt.bash.

The option lists in the script are checked against the CLI parsers, and
the completion functions run in bash against stub salt, salt-call and
salt-key commands. The Python backed lookups (nodegroups, runners, the
salt-ssh roster) run the real Salt code under this interpreter.
"""

import os
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

import salt.utils.files
import salt.utils.parsers

REPO_ROOT = Path(__file__).resolve().parents[4]
COMPLETION = REPO_ROOT / "pkg" / "common" / "salt.bash"

pytestmark = [
    pytest.mark.skip_unless_on_linux,
    pytest.mark.skipif(shutil.which("bash") is None, reason="bash is required"),
]

PARSERS = {
    "salt": salt.utils.parsers.SaltCMDOptionParser,
    "salt-call": salt.utils.parsers.SaltCallOptionParser,
    "salt-cp": salt.utils.parsers.SaltCPOptionParser,
    "salt-key": salt.utils.parsers.SaltKeyOptionParser,
    "salt-run": salt.utils.parsers.SaltRunOptionParser,
    "salt-ssh": salt.utils.parsers.SaltSSHOptionParser,
    "salt-master": salt.utils.parsers.MasterOptionParser,
    "salt-minion": salt.utils.parsers.MinionOptionParser,
    "salt-syndic": salt.utils.parsers.SyndicOptionParser,
    "salt-proxy": salt.utils.parsers.ProxyMinionOptionParser,
    "salt-api": salt.utils.parsers.SaltAPIParser,
    "spm": salt.utils.parsers.SPMParser,
}

# what the stub commands print, in the txt outputter format
STUB = r"""#!/bin/bash
echo "${0##*/} $*" >> "$STUB_CALLS"
case "${0##*/} $*" in
  *salt-key*"-l acc"*) printf 'Accepted Keys:\nweb1\nweb2\ndb1\n' ;;
  *salt-key*"-l un"*)  printf 'Unaccepted Keys:\nnew1\n' ;;
  *salt-key*"-l rej"*) printf 'Rejected Keys:\n' ;;
  *grains.ls*)  printf "web1: ['os', 'os_family', 'id']\ndb1: ['os', 'kernel']\n" ;;
  *"grains.get os") printf 'web1: Ubuntu\ndb1: Debian 12\n' ;;
  "salt-call"*sys.list_functions*) printf "local: ['cmd.run', 'state.apply']\n" ;;
  "salt "*sys.list_functions*)
      printf "web1: ['state.apply', 'state.sls', 'test.ping']\n" ;;
esac
"""


def _parser_options(command):
    """
    Every option string of the parser, "=" appended when it takes a value.
    """
    options = set()
    for option in PARSERS[command]()._get_all_options():
        if option.help and "SUPPRESS" in str(option.help):
            continue
        options.update(option._short_opts)
        suffix = "=" if option.takes_value() else ""
        options.update(f"{name}{suffix}" for name in option._long_opts)
    return options


def _comp_words(line):
    """
    Split a command line into COMP_WORDS the way interactive bash does with
    the default COMP_WORDBREAKS: whitespace separates words, ":", "=" and
    "@" are words of their own, and a quoted part stays whole, quotes
    included.
    """
    words = []
    word = ""
    quote = None
    for char in line:
        if quote:
            word += char
            if char == quote:
                quote = None
        elif char in "'\"":
            word += char
            quote = char
        elif char.isspace():
            if word:
                words.append(word)
            word = ""
        elif char in ":=@":
            if word and word[-1] not in ":=@":
                words.append(word)
                word = ""
            word += char
        else:
            if word and word[-1] in ":=@":
                words.append(word)
                word = ""
            word += char
    words.append(word)
    return words


@pytest.fixture
def env(tmp_path):
    """
    A config dir with nodegroups in master.d and a #!py roster, and a PATH
    with stub salt, salt-call and salt-key commands laid out like the
    onedir: <dir>/<command> next to <dir>/bin/python3.
    """
    bindir = tmp_path / "onedir"
    (bindir / "bin").mkdir(parents=True)
    python = bindir / "bin" / "python3"
    python.write_text(f'#!/bin/sh\nexec {shlex.quote(sys.executable)} "$@"\n')
    stub = bindir / "stub"
    stub.write_text(STUB)
    for path in (python, stub):
        path.chmod(0o755)
    for command in ("salt", "salt-call", "salt-key", "salt-run", "salt-ssh"):
        (bindir / command).symlink_to("stub")

    confdir = tmp_path / "etc"
    (confdir / "master.d").mkdir(parents=True)
    (confdir / "master").write_text(
        f"root_dir: {tmp_path}\npki_dir: {tmp_path}/pki\ncachedir: {tmp_path}/cache\n"
    )
    (confdir / "master.d" / "nodegroups.conf").write_text(
        "nodegroups:\n    webs: L@web1,web2\n    dbs: G@role:db\n"
    )
    (confdir / "roster").write_text(
        textwrap.dedent(
            """\
            #!py
            def run():
                return {f"host{i}": {"host": f"10.0.0.{i}"} for i in range(2)}
            """
        )
    )
    (confdir / "broken-roster").write_text(
        '#!py\ndef run():\n    raise RuntimeError("roster is broken")\n'
    )
    for name in ("home", "run", "state"):
        (tmp_path / name).mkdir()

    environ = {
        "PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}",
        "HOME": str(tmp_path / "home"),
        "XDG_RUNTIME_DIR": str(tmp_path / "run"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
        "STUB_CALLS": str(tmp_path / "calls"),
        "PYTHONPATH": os.pathsep.join(
            filter(None, [str(REPO_ROOT), os.environ.get("PYTHONPATH")])
        ),
        "LC_ALL": "C",
    }
    return {"path": tmp_path, "confdir": confdir, "environ": environ}


def _complete(env, line, cwd=None, extra_env=None):
    """
    Return COMPREPLY for completing at the end of ``line``, run in ``cwd``.
    """
    line = line.format(confdir=env["confdir"])
    words = _comp_words(line)
    script = textwrap.dedent(
        f"""\
        source {shlex.quote(str(COMPLETION))}
        COMP_LINE={shlex.quote(line)}
        COMP_POINT=${{#COMP_LINE}}
        COMP_WORDS=({shlex.join(words)})
        COMP_CWORD={len(words) - 1}
        func=$(complete -p {shlex.quote(words[0])} | sed 's/.* -F \\([^ ]*\\) .*/\\1/')
        "$func"
        printf '%s\\n' "${{COMPREPLY[@]}}"
        """
    )
    ret = subprocess.run(
        ["bash", "--norc", "--noprofile", "-c", script],
        env={**env["environ"], **(extra_env or {})},
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert ret.returncode == 0, ret.stderr
    return {reply for reply in ret.stdout.splitlines() if reply}


@pytest.mark.parametrize("command", sorted(PARSERS))
def test_options_match_the_parser(command):
    """
    The option list of every command is the one of its CLI parser.
    """
    ret = subprocess.run(
        [
            "bash",
            "--norc",
            "--noprofile",
            "-c",
            f'source "$1"; printf "%s\\n" ${{_salt_opts[{command}]}}',
            "bash",
            str(COMPLETION),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert set(ret.stdout.split()) == _parser_options(command)


def test_outputters_match_the_output_modules():
    """
    --out offers every outputter shipped in salt/output.
    """
    outputters = set()
    for path in (REPO_ROOT / "salt" / "output").glob("*.py"):
        if path.name == "__init__.py":
            continue
        with salt.utils.files.fopen(path) as fp_:
            match = re.search(r'^__virtualname__ = "(\w+)"', fp_.read(), re.M)
        outputters.add(match.group(1) if match else path.stem)
    assert outputters == set(
        _complete({"environ": dict(os.environ), "confdir": ""}, "salt --out=")
    )


def test_options_are_global_when_sourced_from_a_function():
    """
    bash-completion loads the script with "." inside a function, so the
    option table must not become a local of that function.
    """
    ret = subprocess.run(
        [
            "bash",
            "--norc",
            "--noprofile",
            "-c",
            'load() { . "$1"; }; load "$1"; echo "${_salt_opts[salt-run]}"',
            "bash",
            str(COMPLETION),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "--async" in ret.stdout.split()


@pytest.mark.parametrize(
    "line,expected",
    [
        # targets
        ("salt ", {"'*'", "web1", "web2", "db1"}),
        ("salt -v w", {"web1", "web2"}),
        ("salt -E d", {"db1"}),
        ("salt -L web1,", {"web1,web2", "web1,db1"}),
        ("salt -N -c {confdir} ", {"dbs", "webs"}),
        ("salt -c {confdir} -N w", {"webs"}),
        ("salt -G o", {"os:", "os_family:"}),
        # readline keeps the colon and completes the text after it
        ("salt -G os:", {"Ubuntu", "Debian 12"}),
        ("salt -G os:U", {"Ubuntu"}),
        ("salt -c {confdir} -C 'G@os:Ubuntu and N@w", {"G@os:Ubuntu and N@webs"}),
        ("salt -C 'G@os:Ubuntu and d", {"G@os:Ubuntu and db1"}),
        ("salt -C 'G@os:Ubuntu or n", {"G@os:Ubuntu or not"}),
        ("salt -I ", set()),
        # functions after the target, nothing for their arguments
        ("salt '*' st", {"state."}),
        ("salt -G os:Ubuntu state.", {"state.apply", "state.sls"}),
        ("salt --out=json '*' te", {"test."}),
        ("salt --output json '*' te", {"test."}),
        ("salt '*' test.ping ", set()),
        # option values
        ("salt --out=j", {"json"}),
        ("salt --out j", {"json"}),
        ("salt --state-output=t", {"terse", "terse_id"}),
        ("salt -l t", {"trace"}),
        ("salt --batch=25", {"25%"}),
        ("salt --compo", {"--compound"}),
        ("salt --time", {"--timeout="}),
        ("salt-call ", {"cmd.", "state."}),
        ("salt-call --local -l debug st", {"state."}),
        ("salt-call state.apply ", set()),
        ("salt-call --tgt-type=g", {"glob", "grain", "grain_pcre"}),
        # salt-cp: -C is --chunked, then the target and local files
        ("salt-cp -C w", {"web1", "web2"}),
        ("salt-cp '*' {confdir}/mast", {"{confdir}/master", "{confdir}/master.d"}),
        # salt-key: -l and -d are --list and --delete
        ("salt-key -a ", {"new1"}),
        ("salt-key -d w", {"web1", "web2"}),
        ("salt-key -l a", {"acc", "accepted", "all"}),
        ("salt-key --log-level=e", {"error"}),
        # salt-run, the daemons and spm
        ("salt-run -c {confdir} job", {"jobs."}),
        ("salt-run -c {confdir} jobs.lookup_j", {"jobs.lookup_jid"}),
        ("salt-master -l c", {"critical"}),
        ("salt-minion --pid", {"--pid-file="}),
        (
            "salt-api --",
            {o for o in _parser_options("salt-api") if o.startswith("--")},
        ),
        (
            "spm ",
            {
                "install",
                "local",
                "repo",
                "remove",
                "build",
                "update_repo",
                "create_repo",
                "files",
                "info",
                "list",
                "close",
            },
        ),
        ("spm local ", {"install", "files", "info"}),
        ("spm -y list r", {"repos"}),
        # salt-ssh: roster hosts, -t is --regen-thin
        ("salt-ssh -c {confdir} ", {"'*'", "host0", "host1"}),
        ("salt-ssh -c {confdir} -t h", {"host0", "host1"}),
        ("salt-ssh -c {confdir} -L host0,", {"host0,host1"}),
        # salt-ssh functions: its wrappers and the execution modules, none
        # with -r/--raw, where a shell command follows the target
        ("salt-ssh -c {confdir} host0 state.app", {"state.apply"}),
        ("salt-ssh -c {confdir} -v '*' test.pi", {"test.ping"}),
        ("salt-ssh -c {confdir} host0 grains.item", {"grains.item", "grains.items"}),
        ("salt-ssh -c {confdir} host0 test.ping ", set()),
        ("salt-ssh -c {confdir} -r host0 ", set()),
    ],
)
def test_completion(env, line, expected):
    expected = {reply.format(confdir=env["confdir"]) for reply in expected}
    assert _complete(env, line) == expected


def test_config_dir_reaches_the_queries(env):
    """
    -c/--config-dir on the command line is passed on to salt and salt-key.
    """
    _complete(env, "salt --config-dir={confdir} '*' te")
    calls = (env["path"] / "calls").read_text().splitlines()
    assert calls
    assert all(f"-c {env['confdir']}" in call for call in calls)


def test_function_lists_are_cached_apart(env):
    """
    salt and salt-call do not read each other's function list.
    """
    assert _complete(env, "salt '*' cm") == set()
    assert _complete(env, "salt-call cm") == {"cmd."}
    assert _complete(env, "salt '*' cm") == set()


def test_broken_roster_is_logged(env):
    """
    A roster that fails to render is reported in the completion log and
    completion goes on with what is left.
    """
    assert _complete(env, "salt-ssh --roster-file={confdir}/broken-roster ") == {"'*'"}
    log = env["path"] / "state" / "salt" / "bash-completion.log"
    assert "roster is broken" in log.read_text()


def test_ssh_functions_load_cleanly(env):
    """
    Loading the salt-ssh wrappers and execution modules writes nothing to
    stderr, which would count as a failed lookup and skip the cache.
    """
    assert "state." in _complete(env, "salt-ssh -c {confdir} host0 sta")
    assert not (env["path"] / "state" / "salt" / "bash-completion.log").exists()
    assert list((env["path"] / "run").glob("salt-ssh-functions-*"))


@pytest.fixture
def project(env):
    """
    A salt-ssh project: a Saltfile pointing salt and salt-ssh at a config
    dir and roster of its own, by paths relative to the project.
    """
    path = env["path"] / "project"
    conf = path / "conf"
    (conf / "master.d").mkdir(parents=True)
    (conf / "master").write_text((env["confdir"] / "master").read_text())
    (conf / "master.d" / "nodegroups.conf").write_text(
        "nodegroups:\n  project-group: L@web1\n"
    )
    (conf / "ssh-roster").write_text(
        "proj1:\n  host: 10.1.0.1\nproj2:\n  host: 10.1.0.2\n"
    )
    (path / "Saltfile").write_text(
        textwrap.dedent(
            """\
            salt:
              config_dir: ./conf
            salt-ssh:
              config_dir: ./conf
              roster_file: ./conf/ssh-roster
            """
        )
    )
    return path


def test_saltfile_in_the_current_directory(env, project):
    assert _complete(env, "salt-ssh ", cwd=project) == {"'*'", "proj1", "proj2"}
    assert _complete(env, "salt -N p", cwd=project) == {"project-group"}


@pytest.mark.parametrize("how", ["environ", "option"])
def test_saltfile_given_explicitly(env, project, how):
    if how == "environ":
        line, extra_env = "salt-ssh p", {"SALT_SALTFILE": str(project / "Saltfile")}
    else:
        line, extra_env = f"salt-ssh --saltfile={project}/Saltfile p", None
    assert _complete(env, line, cwd=project, extra_env=extra_env) == {
        "proj1",
        "proj2",
    }


def test_command_line_wins_over_the_saltfile(env, project):
    """
    An option given on the command line replaces only its own Saltfile
    value, as in SaltfileMixIn: -c leaves the Saltfile roster_file alone.
    """
    assert _complete(env, "salt -c {confdir} -N w", cwd=project) == {"webs"}
    assert _complete(env, "salt-ssh -c {confdir} p", cwd=project) == {
        "proj1",
        "proj2",
    }
    assert _complete(env, "salt-ssh --roster-file {confdir}/roster h", cwd=project) == {
        "host0",
        "host1",
    }


def test_broken_saltfile_is_logged(env, project):
    (project / "Saltfile").write_text("salt-ssh:\n  config_dir: ./conf\nnot yaml\n")
    assert _complete(env, "salt-ssh ", cwd=project) == {"'*'"}
    log = env["path"] / "state" / "salt" / "bash-completion.log"
    assert "Saltfile" in log.read_text()
