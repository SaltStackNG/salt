# bash completion for salt, salt-call, salt-cp, salt-key, salt-run, salt-ssh,
# spm and the salt daemons, shared by the Debian and RPM packages.
#
# TODO: solve somehow completion for  salt -G pythonversion:[tab]
#       (not sure what to do with lists)
# TODO: complete pillar (-I, -J), range (-R) and ipcidr (-S) targets
# TODO: is it ok to use '--timeout 2' ?


# Options of every command: each option string of salt/utils/parsers.py,
# followed by "=" when it takes a value. Generated from the parsers and
# kept in sync by tests/pytests/unit/pkg/test_bash_completion.py.
# bash-completion sources this file inside a function, hence -g.
declare -gA _salt_opts=(
    [salt]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= --module-executors= --executor-opts= -t --timeout=
        --args-stdin --hard-crash --no-parse= -s --static -p --progress
        --failhard --async --subset= -v --verbose --hide-timeout --show-jid
        -b --batch= --batch-size= --batch-wait= --batch-safe-limit=
        --batch-safe-size= --return= --return_config= --return_kwargs= -d
        --doc --documentation --args-separator= --summary --metadata=
        --start-event --output-diff --config-dump --preview-target
        --profile= -H --hosts -E --pcre -L --list -G --grain -P --grain-pcre
        -N --nodegroup -R --range -C --compound -I --pillar -J --pillar-pcre
        -S --ipcidr --delimiter= -a --auth= --eauth= --external-auth= -T
        --make-token --username= --password= --out= --output= --out-indent=
        --output-indent= --out-file= --output-file= --out-file-append
        --output-file-append --no-color --no-colour --force-color
        --force-colour --state-output= --state_output= --state-verbose=
        --state_verbose= -l --log-level= --log-file= --log-file-level="
    [salt-call]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= --proxyid= --module-executors= --executor-opts=
        --cachedir= --args-stdin --hard-crash --no-parse= -g --grains -m
        --module-dirs= -d --doc --documentation --master= --return= --local
        --file-root= --pillar-root= --states-dir= --retcode-passthrough
        --metadata --set-metadata= --id= --skip-grains
        --refresh-grains-cache --no-return-event -t --timeout= --output-diff
        --priv= -r --resources --tgt= --tgt-type= --out= --output=
        --out-indent= --output-indent= --out-file= --output-file=
        --out-file-append --output-file-append --no-color --no-colour
        --force-color --force-colour --state-output= --state_output=
        --state-verbose= --state_verbose= --profiling-path=
        --enable-profiling -l --log-level= --log-file= --log-file-level="
    [salt-cp]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= -t --timeout= --hard-crash -H --hosts -E --pcre -L
        --list -G --grain -P --grain-pcre -N --nodegroup -R --range
        --delimiter= --out= --output= --out-indent= --output-indent=
        --out-file= --output-file= --out-file-append --output-file-append
        --no-color --no-colour --force-color --force-colour --state-output=
        --state_output= --state-verbose= --state_verbose= -C --chunked -n
        --no-compression -l --log-level= --log-file= --log-file-level="
    [salt-key]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= -u --user= --hard-crash -q --quiet -y --yes
        --rotate-aes-key= --preserve-minions= --profile= --auth= --eauth=
        --external-auth= -T --make-token --username= --password= --out=
        --output= --out-indent= --output-indent= --out-file= --output-file=
        --out-file-append --output-file-append --no-color --no-colour
        --force-color --force-colour --state-output= --state_output=
        --state-verbose= --state_verbose= -l --list= -L --list-all -a
        --accept= -A --accept-all -r --reject= -R --reject-all --include-all
        --include-accepted --include-rejected --include-denied -p --print=
        -P --print-all -d --delete= -D --delete-all -f --finger= -F
        --finger-all --master --kind= --list-clients= --accept-client=
        --reject-client= --print-client= --delete-client= --finger-client=
        --gen-keys= --gen-keys-dir= --keysize= --gen-signature --priv=
        --signature-path= --pub= --auto-create --log-level= --log-file=
        --log-file-level="
    [salt-run]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= -t --timeout= --args-stdin --jid= --hard-crash
        --no-parse= -d --doc --documentation --async --skip-grains
        --profile= -a --auth= --eauth= --external-auth= -T --make-token
        --username= --password= --out= --output= --out-indent=
        --output-indent= --out-file= --output-file= --out-file-append
        --output-file-append --no-color --no-colour --force-color
        --force-colour --state-output= --state_output= --state-verbose=
        --state_verbose= --profiling-path= --enable-profiling --quiet -l
        --log-level= --log-file= --log-file-level="
    [salt-ssh]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= --jid= --hard-crash --no-parse= -r --raw --raw-shell
        --roster= --roster-file= --refresh --refresh-cache --max-procs=
        --extra-filerefs= --min-extra-modules= --thin-extra-modules=
        --thin-exclude-saltexts -v --verbose -s --static -w --wipe -W
        --rand-thin-dir -t --regen-thin --thin --relenv --python2-bin=
        --python3-bin= --pre-flight -H --hosts -E --pcre -L --list -G
        --grain -P --grain-pcre -N --nodegroup -R --range --delimiter=
        --out= --output= --out-indent= --output-indent= --out-file=
        --output-file= --out-file-append --output-file-append --no-color
        --no-colour --force-color --force-colour --state-output=
        --state_output= --state-verbose= --state_verbose=
        --remote-port-forwards= --disable-keepalive --keepalive-interval=
        --keepalive-count-max= --ssh-option= --priv= --priv-passwd= -i
        --ignore-host-keys --no-host-keys --user= --passwd= --askpass
        --key-deploy --identities-only --sudo --update-roster --scan-ports=
        --scan-timeout= -l --log-level= --log-file= --log-file-level="
    [salt-master]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= -u --user= -d --daemon --pid-file= --disable-keepalive
        -l --log-level= --log-file= --log-file-level="
    [salt-minion]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= -u --user= -d --daemon --pid-file= --disable-keepalive
        -l --log-level= --log-file= --log-file-level="
    [salt-syndic]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= -u --user= -d --daemon --pid-file= --disable-keepalive
        -l --log-level= --log-file= --log-file-level="
    [salt-proxy]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= --proxyid= -u --user= -d --daemon --pid-file=
        --disable-keepalive -l --log-level= --log-file= --log-file-level="
    [salt-api]="--version -V --versions-report -h --help -c --config-dir= -d
        --daemon --pid-file= --disable-keepalive -l --log-level= --log-file=
        --log-file-level="
    [spm]="--version -V --versions-report -h --help --saltfile= -c
        --config-dir= -y --assume-yes -f --force -v --verbose -l
        --log-level= --log-file= --log-file-level="
)

_salt_outputters="highstate json key nested no_return pprint progress raw table txt yaml"
_salt_log_levels="all garbage trace debug profile info warning error critical quiet"
_salt_state_outputs="full terse mixed changes filter full_id terse_id mixed_id changes_id filter_id"
_salt_tgt_types="glob pcre list grain grain_pcre pillar pillar_pcre nodegroup range compound ipcidr"


# Print the value of the last of the given options before the word being
# completed. bash splits "--opt=value" into "--opt" "=" "value".
_salt_opt_value(){
    local i opt value=""
    for ((i=1; i<COMP_CWORD; i++)); do
        for opt in "$@"; do
            [ "${COMP_WORDS[i]}" = "${opt}" ] || continue
            if [ "${COMP_WORDS[i+1]}" = "=" ]; then
                [ $((i+2)) -lt ${COMP_CWORD} ] && value="${COMP_WORDS[i+2]}"
            elif [ $((i+1)) -lt ${COMP_CWORD} ]; then
                value="${COMP_WORDS[i+1]}"
            fi
        done
    done
    printf '%s' "${value/#\~/${HOME}}"
}

# Set _salt_cdir and _salt_c_args from -c/--config-dir on the command line,
# so that the salt, salt-call, salt-key and salt-run queries use the same
# config. The caller declares both as local.
_salt_init_config(){
    _salt_cdir="$(_salt_opt_value -c --config-dir)"
    _salt_c_args=()
    [ -n "${_salt_cdir}" ] && _salt_c_args=(-c "${_salt_cdir}")
}

# Print the Saltfile the command loads, searched like SaltfileMixIn in
# salt/utils/parsers.py: --saltfile, $SALT_SALTFILE, ./Saltfile and
# ~/.salt/Saltfile. Its relative paths are relative to the current
# directory.
_salt_saltfile(){
    local path
    path="$(_salt_opt_value --saltfile)"
    [ -n "${path}" ] || path="${SALT_SALTFILE}"
    if [ -z "${path}" ]; then
        if [ -f "${PWD}/Saltfile" ]; then
            path="${PWD}/Saltfile"
        elif [ -f "${HOME}/.salt/Saltfile" ]; then
            path="${HOME}/.salt/Saltfile"
        fi
    fi
    printf '%s' "${path}"
}

# Set cur and prev for the word being completed. "--opt=<Tab>" reaches us
# as "--opt" "=": readline keeps the "=" and completes what follows it, so
# complete an empty word after "--opt".
_salt_init_words(){
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    if [ "${cur}" = "=" ] && [[ "${prev}" == --* ]]; then
        cur=""
    elif [ "${prev}" = "=" ] && [[ "${COMP_WORDS[COMP_CWORD-2]}" == --* ]]; then
        prev="${COMP_WORDS[COMP_CWORD-2]}"
    fi
}

# Print the positional arguments of command $1 before the word being
# completed, one per line: the words that are neither options nor option
# values. Words bash split at ":", "@" or "=" are joined again first, so
# that the "os:Ubuntu" target counts once.
_salt_positionals(){
    local cmd="$1" line="${COMP_LINE:0:COMP_POINT}" pos=0 i w lead rest
    local short="" skip=0
    local -a words=()
    local -A takes=()

    # a short option takes a value when the long one after it in the
    # option list does ("-c --config-dir=")
    for w in ${_salt_opts[${cmd}]}; do
        if [[ "${w}" == --*= ]]; then
            takes["${w%=}"]=1
            [ -n "${short}" ] && takes["${short}"]=1
        fi
        if [[ "${w}" == --* ]]; then
            [[ "${w}" == --*= ]] || short=""
        else
            short="${w}"
        fi
    done

    for ((i=0; i<=COMP_CWORD; i++)); do
        w="${COMP_WORDS[i]}"
        rest="${line:pos}"
        lead="${rest%%"${w}"*}"
        pos=$((pos + ${#lead} + ${#w}))
        if [ ${i} -eq ${COMP_CWORD} ]; then
            # the word being completed may continue the previous one; an
            # empty word follows a blank
            [ ${i} -gt 0 ] && [ -n "${w}" ] && [ -z "${lead}" ] && unset 'words[-1]'
            break
        fi
        if [ ${i} -gt 0 ] && [ -z "${lead}" ]; then
            words[-1]+="${w}"
        else
            words+=("${w}")
        fi
    done

    for w in "${words[@]:1}"; do
        if [ ${skip} -eq 1 ]; then
            skip=0
            continue
        fi
        case "${w}" in
            --*=*) ;;
            -?*) [ -n "${takes[${w}]}" ] && skip=1 ;;
            *) printf '%s\n' "${w}" ;;
        esac
    done
}

# Print the targeting type selected by the options on the command line.
# $1 = command: salt-cp uses -C for --chunked, not --compound.
_salt_target_type(){
    local i type=glob
    for ((i=1; i<COMP_CWORD; i++)); do
        case "${COMP_WORDS[i]}" in
            -E|--pcre) type=pcre ;;
            -L|--list) type=list ;;
            -G|--grain) type=grain ;;
            -P|--grain-pcre) type=grain_pcre ;;
            -N|--nodegroup) type=nodegroup ;;
            -R|--range) type=range ;;
            -I|--pillar) type=pillar ;;
            -J|--pillar-pcre) type=pillar_pcre ;;
            -S|--ipcidr) type=ipcidr ;;
            -C|--compound)
                [[ " ${_salt_opts[$1]} " == *" --compound "* ]] && type=compound ;;
        esac
    done
    printf '%s' "${type}"
}

# Add the lines of stdin that start with $1 to COMPREPLY, each prefixed
# with $2. Unlike compgen -W, a line is neither split nor glob expanded,
# so the quoted '*' target stays literal.
_salt_compreply_lines(){
    local line
    while IFS= read -r line; do
        [ -n "${line}" ] && [[ "${line}" == "$1"* ]] && COMPREPLY+=("$2${line}")
    done
}

# Do not append a space after a single completion that is meant to be
# continued: "state." (function), "os:" (grain) or "--timeout=" (option).
_salt_nospace(){
    if [ ${#COMPREPLY[@]} -eq 1 ] && [[ "${COMPREPLY[0]}" == *[.:=] ]]; then
        compopt -o nospace 2>/dev/null
    fi
    return 0
}

# Complete the options of command $1.
_salt_complete_options(){
    COMPREPLY=($(compgen -W "${_salt_opts[$1]}" -- "${cur}"))
    _salt_nospace
}

# Complete the value of option $1 when it is one every command treats the
# same way. Return 1 for any other option.
_salt_complete_value(){
    case "$1" in
        -c|--config-dir|-m|--module-dirs|--gen-keys-dir|--cachedir|\
        --file-root|--pillar-root|--states-dir|--profiling-path)
            COMPREPLY=($(compgen -d -- "${cur}"))
            ;;
        --saltfile|--log-file|--out-file|--output-file|--pid-file|\
        --key-logfile|--priv|--pub|--signature-path|--roster-file)
            COMPREPLY=($(compgen -f -- "${cur}"))
            ;;
        --out|--output)
            COMPREPLY=($(compgen -W "${_salt_outputters}" -- "${cur}"))
            ;;
        --state-output|--state_output)
            COMPREPLY=($(compgen -W "${_salt_state_outputs}" -- "${cur}"))
            ;;
        --state-verbose|--state_verbose)
            COMPREPLY=($(compgen -W "True False" -- "${cur}"))
            ;;
        -l|--log-level|--log-file-level)
            COMPREPLY=($(compgen -W "${_salt_log_levels}" -- "${cur}"))
            ;;
        -u|--user)
            COMPREPLY=($(compgen -u -- "${cur}"))
            ;;
        -t|--timeout)
            # those numbers are just a hint
            COMPREPLY=($(compgen -W "1 2 3 4 5 10 15 20 30 60 90 120 180 300" -- "${cur}"))
            ;;
        -b|--batch|--batch-size)
            COMPREPLY=($(compgen -W "1 2 3 4 5 10 20 50 100 10% 25% 50%" -- "${cur}"))
            ;;
        --keysize)
            COMPREPLY=($(compgen -W "2048 3072 4096 6144 8192" -- "${cur}"))
            ;;
        --tgt-type)
            COMPREPLY=($(compgen -W "${_salt_tgt_types}" -- "${cur}"))
            ;;
        *)
            return 1
            ;;
    esac
    return 0
}

# Print the python3 that Salt runs under for command $1. The onedir keeps
# it in <onedir>/bin/python3 next to the entry points (the package builds
# rewrite their shebangs to "#!/bin/sh"); a venv or system install names
# it in the shebang.
_salt_python(){
    local bin py=""
    bin="$(readlink -f "$(command -v "$1")" 2>/dev/null)"
    if [ -n "${bin}" ]; then
        if [ -x "${bin%/*}/bin/python3" ]; then
            py="${bin%/*}/bin/python3"
        elif [ -x "${bin%/*}/python3" ]; then
            py="${bin%/*}/python3"
        else
            py="$(head -n1 "${bin}" 2>/dev/null | sed -n 's/^#![[:space:]]*//p')"
            case "${py%% *}" in
                */sh|*/bash|*/dash) py="" ;;
            esac
        fi
    fi
    [ -n "${py}" ] && [ -x "${py%% *}" ] || py=python3
    printf '%s' "${py}"
}

# Run the Python code $3 with the arguments $4... under the interpreter of
# command $1 and print its output. A result is cached for a minute under
# the name $2, as the code may render a roster or read the master config.
# Errors of the last failed run are kept in
# ${XDG_STATE_HOME:-~/.local/state}/salt/bash-completion.log
# The run is cut after _salt_py_timeout seconds (default 5).
# The code gets cli_config(prog, **cli): the options of command prog, the
# non-empty command line values in cli over its Saltfile section, with
# config_dir defaulting to /etc/salt.
_salt_py_query(){
    local cmd="$1" name="$2" code="$3" py key cache log tmp rc saltfile
    local limit="${_salt_py_timeout:-5}"
    shift 3
    saltfile="$(_salt_saltfile)"
    # the Saltfile and the directory its relative paths start from select
    # the result too
    key="$(printf '%s|' "$@" "${saltfile}" "${saltfile:+$(stat -c %Y "${saltfile}" 2>/dev/null)}" "${saltfile:+${PWD}}" \
        | md5sum | cut -c1-16)"
    cache="${XDG_RUNTIME_DIR:-/tmp}/salt-${name}-${UID}-${key}"
    if [ -s "${cache}" ] && [ $(( $(date +%s) - $(stat -c %Y "${cache}") )) -lt 60 ]; then
        cat "${cache}"
        return 0
    fi

    py="$(_salt_python "${cmd}")"
    log="${XDG_STATE_HOME:-${HOME}/.local/state}/salt/bash-completion.log"
    mkdir -p "${log%/*}" 2>/dev/null || log=/dev/null
    tmp="$(mktemp "${cache}.XXXXXX" 2>/dev/null)" || return 0

    _SALT_COMP_SALTFILE="${saltfile}" timeout "${limit}" ${py} -c "import logging, os, sys
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format='%(asctime)s [%(name)s][%(levelname)s] %(message)s',
)

def cli_config(prog, **cli):
    import salt.config
    conf = {}
    saltfile = os.environ.get('_SALT_COMP_SALTFILE')
    if saltfile:
        conf.update(salt.config._read_conf_file(saltfile).get(prog) or {})
    conf.update({key: value for key, value in cli.items() if value})
    conf['config_dir'] = conf.get('config_dir') or '/etc/salt'
    return conf

${code}" "$@" >"${tmp}" 2>"${tmp}.err"
    rc=$?

    # Salt logs some failures (a roster render error, ...) instead of
    # raising, so a non-empty stderr counts as a failure too: keep it in
    # the log and do not cache
    if [ ${rc} -ne 0 ] || [ -s "${tmp}.err" ]; then
        {
            printf '=== %s %s completion (rc=%s)' "$(date '+%F %T')" "${name}" "${rc}"
            printf ' %q' "$@"
            printf '\n'
            [ -n "${saltfile}" ] && printf 'Saltfile %s, cwd %s\n' "${saltfile}" "${PWD}"
            [ ${rc} -eq 124 ] && echo "timed out after ${limit} seconds"
            cat "${tmp}.err"
        } >"${log}" 2>/dev/null
        cat "${tmp}"
        rm -f "${tmp}" "${tmp}.err"
        return 0
    fi

    rm -f "${tmp}.err"
    mv -f "${tmp}" "${cache}"
    cat "${cache}"
}

# Grain names, one per line, each followed by ":" for the value completion.
# $1 = "local" to ask salt-call instead of all minions.
_salt_get_grains(){
    if [ "$1" = 'local' ] ; then
        salt-call "${_salt_c_args[@]}" --log-level=quiet --out=txt -- grains.ls
    else
        salt "${_salt_c_args[@]}" '*' --timeout 2 --hide-timeout --log-level=quiet --out=txt -- grains.ls
    fi | sed "s/^[^[]*\[//;s/[],']//g;s/ /\n/g" | sed '/^$/d;s/$/:/' | sort -u
}

# Values of grain $1, one per line.
# $2 = "local" to ask salt-call instead of all minions.
_salt_get_grain_values(){
    if [ "$2" = 'local' ] ; then
        salt-call "${_salt_c_args[@]}" --log-level=quiet --out=txt -- grains.get "$1"
    else
        salt "${_salt_c_args[@]}" '*' --timeout 2 --hide-timeout --log-level=quiet --out=txt -- grains.get "$1"
    fi | sed 's/^[^:]*: //' | sed '/^[[:space:]]*$/d' | sort -u
}

_salt_get_keys(){
    local type
    for type in "$@"; do
      # remove header from data:
      salt-key "${_salt_c_args[@]}" --no-color -l "${type}" | tail -n+2
    done
}

# Nodegroup names from the master config of the command being completed,
# includes (master.d/*.conf) and any YAML layout included.
_salt_get_nodegroups(){
    _salt_py_query salt nodegroups '
import salt.config
conf = cli_config(sys.argv[1], config_dir=sys.argv[2])
opts = salt.config.master_config(os.path.join(conf["config_dir"], "master"))
print("\n".join(sorted(str(name) for name in (opts.get("nodegroups") or {}))))
' "${COMP_WORDS[0]##*/}" "${_salt_cdir}"
}

# $1 = "local" (salt-call), "remote" (salt) or "runner" (salt-run)
_salt_list_functions(){
    # salt-call: get all functions on this minion
    # salt: get all functions on all minions
    # salt-run: load the runners of the master config
    # salt-ssh: load the salt-ssh wrappers and the execution modules
    # sed: remove all array overhead and convert to newline separated list
    # sort: chop out doubled entries, so overhead is minimal later during actual completion
    case "$1" in
        local)
            salt-call "${_salt_c_args[@]}" --log-level=quiet --out=txt -- sys.list_functions \
              | sed "s/^.*\[//;s/[],']//g;s/ /\n/g"
            ;;
        remote)
            salt "${_salt_c_args[@]}" '*' --timeout 2 --hide-timeout --log-level=quiet --out=txt -- sys.list_functions \
              | sed "s/^.*\[//;s/[],']//g;s/ /\n/g"
            ;;
        runner)
            _salt_py_query salt-run runner-functions '
import salt.config, salt.loader
conf = cli_config("salt-run", config_dir=sys.argv[1])
opts = salt.config.master_config(os.path.join(conf["config_dir"], "master"))
print("\n".join(sorted(salt.loader.runner(opts))))
' "${_salt_cdir}"
            ;;
        ssh)
            # salt-ssh runs its wrapper of a function (state.*, grains.*,
            # ...) or else the execution module from the thin built out of
            # this Salt. The modules pass __virtual__ for the grains of this
            # host, not of the target: close enough for completion.
            local _salt_py_timeout=15
            _salt_py_query salt-ssh ssh-functions '
import salt.config, salt.loader
conf = cli_config("salt-ssh", config_dir=sys.argv[1])
master = salt.config.master_config(os.path.join(conf["config_dir"], "master"))
names = set(salt.loader.ssh_wrapper(master))
opts = salt.config.minion_config(None)
for key in ("root_dir", "cachedir", "pki_dir", "extension_modules"):
    opts[key] = master[key]
opts["file_client"] = "local"
opts["grains"] = salt.loader.grains(opts)
names.update(salt.loader.minion_mods(opts, utils=salt.loader.utils(opts)))
print("\n".join(sorted(names)))
' "${_salt_cdir}"
            ;;
    esac | sed '/^$/d' | sort -u
}

# Function names matching ${cur}, each cut after the next dot so that
# "st" completes to "state." first. $1 = "local", "remote", "runner" or
# "ssh".
_salt_get_coms() {
    local cache cache_timeout tmp scope saltfile
    # SALT_COMP_CACHE_FUNCTIONS is a path prefix; the lists must not
    # share a file
    if [ -n "${SALT_COMP_CACHE_FUNCTIONS}" ]; then
        cache="${SALT_COMP_CACHE_FUNCTIONS}-${1}"
    else
        cache="${HOME}/.cache/salt-${1}-comp-cache_functions"
    fi
    # the commands read the Saltfile, whose relative paths start from the
    # current directory, so it selects the list like -c does
    scope="${_salt_cdir}"
    saltfile="$(_salt_saltfile)"
    [ -n "${saltfile}" ] && scope="${scope}|${saltfile}|${PWD}"
    if [ -n "${scope}" ]; then
        cache="${cache}-$(printf '%s' "${scope}" | md5sum | cut -c1-16)"
    fi
    cache_timeout="${SALT_COMP_CACHE_TIMEOUT:-last hour}"

    mkdir -p "${cache%/*}" 2>/dev/null

    # Regenerate cache if timed out; an empty list (master or minion down)
    # is not cached, so the next completion asks again
    if [[ "$(stat --format=%Z "${cache}" 2>/dev/null)" -lt "$(date --date="${cache_timeout}" +%s)" ]]; then
        tmp="$(mktemp "${cache}.XXXXXX" 2>/dev/null)" || return 0
        _salt_list_functions "$1" > "${tmp}"
        if [ -s "${tmp}" ]; then
            mv -f "${tmp}" "${cache}"
        else
            rm -f "${tmp}"
        fi
    fi
    [ -r "${cache}" ] || return 0

    # filter results, to only print the part to next dot (or end of function)
    awk -v cur="${cur}" 'index($0, cur) == 1 {
        rest = substr($0, length(cur) + 1)
        dot = index(rest, ".")
        print dot ? cur substr(rest, 1, dot) : $0
    }' "${cache}" | sort -u
}

# Complete the functions of $1 ("local", "remote", "runner" or "ssh").
_salt_complete_functions(){
    _salt_compreply_lines "${cur}" < <(_salt_get_coms "$1")
    # If there are still dots in the suggestion, do not append space
    _salt_nospace
}

# Complete a "-G grain:value" target. bash splits it at the colon:
# "os:<Tab>" reaches us as "os" ":" and readline keeps the colon.
_salt_complete_grain_target(){
    if [ "${cur}" = ":" ]; then
        cur=""
        _salt_compreply_lines "" < <(_salt_get_grain_values "${prev}")
    elif [ "${prev}" = ":" ]; then
        _salt_compreply_lines "${cur}" < <(_salt_get_grain_values "${COMP_WORDS[COMP_CWORD-2]}")
    else
        _salt_compreply_lines "${cur}" < <(_salt_get_grains)
        _salt_nospace
    fi
}

# Complete a "-C" compound target. It has spaces, so it is quoted: bash
# hands over the whole quoted word, readline replaces the text after the
# opening quote and closes the quote on a single match. The matchers
# ("G@", ...) are only listed for an empty term, as inserting one alone
# would close the quote.
_salt_complete_compound(){
    local word head term
    case "${cur}" in
        \'*|\"*) word="${cur:1}" ;;
        *)
            # unquoted, so a single term; bash splits it at "@" and ":"
            _salt_compreply_lines "${cur}" < <(_salt_get_keys acc)
            return 0
            ;;
    esac
    term="${word##* }"
    head="${word%"${term}"}"
    if [[ "${term}" == N@* ]]; then
        _salt_compreply_lines "${term#N@}" "${head}N@" < <(_salt_get_nodegroups)
        return 0
    fi
    if [ -z "${term}" ]; then
        _salt_compreply_lines "" "${head}" < <(printf '%s\n' G@ P@ I@ J@ E@ L@ S@ N@ R@ and or not)
    else
        _salt_compreply_lines "${term}" "${head}" < <(printf '%s\n' and or not)
    fi
    _salt_compreply_lines "${term}" "${head}" < <(_salt_get_keys acc)
}

# Complete a comma separated list of the IDs printed by "$@", skipping the
# IDs already listed.
_salt_complete_id_list(){
    local id prefix=""
    [[ "${cur}" == *,* ]] && prefix="${cur%,*},"
    while IFS= read -r id; do
        [ -n "${id}" ] || continue
        [[ ",${prefix}" == *",${id},"* ]] && continue
        [[ "${id}" == "${cur##*,}"* ]] && COMPREPLY+=("${prefix}${id}")
    done < <("$@")
}

# Complete the target of command $1 for its targeting type; "${@:2}"
# prints the known IDs (minion keys, roster hosts).
_salt_complete_target(){
    local cmd="$1"
    shift
    case "$(_salt_target_type "${cmd}")" in
        glob)
            _salt_compreply_lines "${cur}" < <(echo "'*'"; "$@")
            ;;
        pcre)
            _salt_compreply_lines "${cur}" < <("$@")
            ;;
        list)
            _salt_complete_id_list "$@"
            ;;
        grain|grain_pcre)
            _salt_complete_grain_target
            ;;
        nodegroup)
            _salt_compreply_lines "${cur}" < <(_salt_get_nodegroups)
            ;;
        compound)
            _salt_complete_compound
            ;;
    esac
    # pillar, range and ipcidr targets: nothing to offer
}


_salt(){
    local cur prev _salt_cdir npos
    local -a _salt_c_args
    COMPREPLY=()
    _salt_init_words
    _salt_init_config

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options salt
        return 0
    fi
    _salt_complete_value "${prev}" && return 0

    # salt [options] <target> <function> [arguments]
    npos=$(_salt_positionals salt | wc -l)
    case ${npos} in
        0) _salt_complete_target salt _salt_get_keys acc ;;
        1) _salt_complete_functions remote ;;
    esac
    return 0
}

complete -F _salt salt


_saltkey(){
    local cur prev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    _salt_init_words
    _salt_init_config

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options salt-key
        return 0
    fi

    # -l, -d and -u are --list, --delete and --user here
    case "${prev}" in
     -a|--accept)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys un rej)
        ;;
     -r|--reject)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys acc un)
        ;;
     -d|--delete|-p|--print|-f|--finger)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys acc un rej)
        ;;
     -l|--list)
        COMPREPLY=($(compgen -W "pre un acc accepted unaccepted rej rejected den denied all" -- "${cur}"))
        ;;
     *)
        _salt_complete_value "${prev}"
        ;;
    esac
    return 0
}

complete -F _saltkey salt-key


_saltcall(){
    local cur prev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    _salt_init_words
    _salt_init_config

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options salt-call
        return 0
    fi
    _salt_complete_value "${prev}" && return 0

    # salt-call [options] <function> [arguments]
    [ "$(_salt_positionals salt-call | wc -l)" -eq 0 ] && _salt_complete_functions local
    return 0
}

complete -F _saltcall salt-call


_saltcp(){
    local cur prev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    _salt_init_words
    _salt_init_config

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options salt-cp
        return 0
    fi
    _salt_complete_value "${prev}" && return 0

    # salt-cp [options] <target> <source>... <dest>
    if [ "$(_salt_positionals salt-cp | wc -l)" -eq 0 ]; then
        _salt_complete_target salt-cp _salt_get_keys acc
    else
        COMPREPLY=($(compgen -f -- "${cur}"))
        compopt -o filenames 2>/dev/null
    fi
    return 0
}

complete -F _saltcp salt-cp


_saltrun(){
    local cur prev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    _salt_init_words
    _salt_init_config

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options salt-run
        return 0
    fi
    _salt_complete_value "${prev}" && return 0

    # salt-run [options] <function> [arguments]
    [ "$(_salt_positionals salt-run | wc -l)" -eq 0 ] && _salt_complete_functions runner
    return 0
}

complete -F _saltrun salt-run


# Roster files go through the Salt renderer system (#!py, #!jinja|yaml, ...)
# and other roster backends (ansible, sshconfig, scan, ...) compute their
# targets at runtime, so the host list is resolved by Salt itself.
_salt_ssh_hosts(){
    # $1 = config dir, $2 = roster file, $3 = roster backend as given on
    # the command line, empty for the Saltfile value or the default
    _salt_py_query salt-ssh ssh-hosts '
import salt.config, salt.roster
conf = cli_config(
    "salt-ssh", config_dir=sys.argv[1], roster_file=sys.argv[2], roster=sys.argv[3]
)
opts = salt.config.master_config(os.path.join(conf["config_dir"], "master"))
opts["roster_file"] = conf.get("roster_file") or os.path.join(conf["config_dir"], "roster")
roster = salt.roster.Roster(opts, conf.get("roster") or opts.get("roster") or "flat")
print("\n".join(sorted(roster.targets("*", "glob"))))
' "$1" "$2" "$3"
}

# Print "raw" when salt-ssh runs a shell command (-r/--raw/--raw-shell).
_salt_raw_shell(){
    local i
    for ((i=1; i<COMP_CWORD; i++)); do
        case "${COMP_WORDS[i]}" in
            -r|--raw|--raw-shell) echo raw; return 0 ;;
        esac
    done
}

_saltssh(){
    local cur prev cdir roster_file roster_backend _salt_cdir npos
    COMPREPLY=()
    _salt_init_words

    # the defaults and the Saltfile values are resolved by _salt_ssh_hosts
    cdir="$(_salt_opt_value -c --config-dir)"
    _salt_cdir="${cdir}"
    roster_file="$(_salt_opt_value --roster-file)"
    roster_backend="$(_salt_opt_value --roster)"

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options salt-ssh
        return 0
    fi

    case "${prev}" in
        --roster)
            COMPREPLY=($(compgen -W "flat ansible cache dir range scan sshconfig sshknownhosts" -- "${cur}"))
            return 0
            ;;
        -t)
            # --regen-thin, not --timeout
            ;;
        *)
            _salt_complete_value "${prev}" && return 0
            ;;
    esac

    # salt-ssh [options] <target> <function> [arguments], or a shell
    # command for the target with -r/--raw
    npos=$(_salt_positionals salt-ssh | wc -l)
    if [ "${npos}" -eq 0 ]; then
        _salt_complete_target salt-ssh \
            _salt_ssh_hosts "${cdir}" "${roster_file}" "${roster_backend}"
    elif [ "${npos}" -eq 1 ] && [ -z "$(_salt_raw_shell)" ]; then
        _salt_complete_functions ssh
    fi
    return 0
}

complete -F _saltssh salt-ssh


# salt-master, salt-minion, salt-syndic, salt-proxy, salt-api: options only
_salt_daemon(){
    local cur prev
    COMPREPLY=()
    _salt_init_words

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options "${COMP_WORDS[0]##*/}"
        return 0
    fi
    _salt_complete_value "${prev}"
    return 0
}

complete -F _salt_daemon salt-master salt-minion salt-syndic salt-proxy salt-api


_spm(){
    local cur prev
    local -a args
    COMPREPLY=()
    _salt_init_words

    if [[ "${cur}" == -* ]] ; then
        _salt_complete_options spm
        return 0
    fi
    _salt_complete_value "${prev}" && return 0

    mapfile -t args < <(_salt_positionals spm)
    case "${args[0]}" in
        "")
            COMPREPLY=($(compgen -W "install local repo remove build update_repo create_repo files info list close" -- "${cur}"))
            ;;
        local)
            if [ ${#args[@]} -eq 1 ]; then
                COMPREPLY=($(compgen -W "install files info" -- "${cur}"))
            else
                COMPREPLY=($(compgen -f -- "${cur}"))
                compopt -o filenames 2>/dev/null
            fi
            ;;
        repo)
            [ ${#args[@]} -eq 1 ] && COMPREPLY=($(compgen -W "list packages search update create" -- "${cur}"))
            ;;
        list)
            [ ${#args[@]} -eq 1 ] && COMPREPLY=($(compgen -W "packages files repos" -- "${cur}"))
            ;;
        build|create_repo)
            COMPREPLY=($(compgen -d -- "${cur}"))
            compopt -o filenames 2>/dev/null
            ;;
    esac
    return 0
}

complete -F _spm spm
