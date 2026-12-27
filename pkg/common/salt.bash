# TODO: solve somehow completion for  salt -G pythonversion:[tab]
#       (not sure what to do with lists)
# TODO: --range[tab] --   how?
# TODO: --compound[tab] -- how?
# TODO: use history to extract some words, esp. if ${cur} is empty
# TODO: TEST EVERYTHING a lot
# TODO: is it ok to use '--timeout 2' ?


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
# so that the salt, salt-call and salt-key queries use the same config.
# The caller declares both as local.
_salt_init_config(){
    _salt_cdir="$(_salt_opt_value -c --config-dir)"
    _salt_c_args=()
    [ -n "${_salt_cdir}" ] && _salt_c_args=(-c "${_salt_cdir}")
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
_salt_py_query(){
    local cmd="$1" name="$2" code="$3" py key cache log tmp rc
    shift 3
    key="$(printf '%s|' "$@" | md5sum | cut -c1-16)"
    cache="${XDG_RUNTIME_DIR:-/tmp}/salt-${name}-${UID}-${key}"
    if [ -s "${cache}" ] && [ $(( $(date +%s) - $(stat -c %Y "${cache}") )) -lt 60 ]; then
        cat "${cache}"
        return 0
    fi

    py="$(_salt_python "${cmd}")"
    log="${XDG_STATE_HOME:-${HOME}/.local/state}/salt/bash-completion.log"
    mkdir -p "${log%/*}" 2>/dev/null || log=/dev/null
    tmp="$(mktemp "${cache}.XXXXXX" 2>/dev/null)" || return 0

    timeout 5 ${py} -c "import logging, sys
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format='%(asctime)s [%(name)s][%(levelname)s] %(message)s',
)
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
            [ ${rc} -eq 124 ] && echo "timed out after 5 seconds"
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

# Nodegroup names from the master config, includes (master.d/*.conf)
# and any YAML layout included.
_salt_get_nodegroups(){
    _salt_py_query salt nodegroups '
import salt.config
opts = salt.config.master_config(sys.argv[1] + "/master")
print("\n".join(sorted(str(name) for name in (opts.get("nodegroups") or {}))))
' "${_salt_cdir:-/etc/salt}"
}

_salt_list_functions(){
    # salt-call: get all functions on this minion
    # salt: get all functions on all minions
    # sed: remove all array overhead and convert to newline separated list
    # sort: chop out doubled entries, so overhead is minimal later during actual completion
    if [ "$1" = 'local' ] ; then
        salt-call "${_salt_c_args[@]}" --log-level=quiet --out=txt -- sys.list_functions
    else
        salt "${_salt_c_args[@]}" '*' --timeout 2 --hide-timeout --log-level=quiet --out=txt -- sys.list_functions
    fi | sed "s/^.*\[//;s/[],']//g;s/ /\n/g" | sed '/^$/d' | sort -u
}

# Function names matching ${cur}, each cut after the next dot so that
# "st" completes to "state." first. $1 = "local" (salt-call) or "remote".
_salt_get_coms() {
    local cache cache_timeout tmp
    # SALT_COMP_CACHE_FUNCTIONS is a path prefix; local and remote lists
    # must not share a file
    if [ -n "${SALT_COMP_CACHE_FUNCTIONS}" ]; then
        cache="${SALT_COMP_CACHE_FUNCTIONS}-${1}"
    else
        cache="${HOME}/.cache/salt-${1}-comp-cache_functions"
    fi
    if [ -n "${_salt_cdir}" ]; then
        cache="${cache}-$(printf '%s' "${_salt_cdir}" | md5sum | cut -c1-16)"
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

_salt(){

    local cur prev opts _salt_coms pprev ppprev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    if [ ${COMP_CWORD} -gt 2 ]; then
        pprev="${COMP_WORDS[COMP_CWORD-2]}"
    fi
    if [ ${COMP_CWORD} -gt 3 ]; then
        ppprev="${COMP_WORDS[COMP_CWORD-3]}"
    fi
    _salt_init_config

    opts="-h --help -d --doc --documentation --version --versions-report -c \
          --config-dir= -v --verbose -t --timeout= -s --static -b --batch= \
          --batch-size= -E --pcre -L --list -G --grain --grain-pcre -N \
          --nodegroup -R --range -C --compound -I --pillar \
          --return= -a --auth= --eauth= --extended-auth= -T --make-token -S \
          --ipcidr --out=pprint --out=yaml --out=overstatestage --out=json \
          --out=raw --out=highstate --out=key --out=txt --no-color --out-indent= "

    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
        _salt_nospace
        return 0
    fi

    # grain values: ":" is in COMP_WORDBREAKS, so "-G os:" reaches us as
    # "-G" "os" ":" and the value typed after the colon as one more word
    case "${pprev}" in
    -G|--grain|--grain-pcre)
    if [ "${cur}" = ":" ]; then
        # the reply replaces the ":" word, so put the colon back
        _salt_compreply_lines "" ":" < <(_salt_get_grain_values "${prev}")
        return 0
    fi
    ;;
    esac
    case "${ppprev}" in
    -G|--grain|--grain-pcre)
        if [ "${prev}" = ":" ]; then
        _salt_compreply_lines "${cur}" < <(_salt_get_grain_values "${pprev}")
        return 0
        fi
    ;;
    esac

    if [ "${cur}" = "=" ] && [[ "${prev}" == --* ]]; then
       cur=""
    fi
    if [ "${prev}" = "=" ] && [[ "${pprev}" == --* ]]; then
       prev="${pprev}"
    fi

   case "${prev}" in

     -c|--config-dir)
        COMPREPLY=($(compgen -d -- "${cur}"))
        return 0
        ;;
     salt)
        COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
        _salt_compreply_lines "${cur}" < <(echo "'*'"; _salt_get_keys acc)
        _salt_nospace
        return 0
        ;;
     -E|--pcre)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys acc)
        return 0
        ;;
     -G|--grain|--grain-pcre)
        _salt_compreply_lines "${cur}" < <(_salt_get_grains)
        _salt_nospace
        return 0
        ;;
     -C|--compound)
        COMPREPLY=() # TODO: finish this one? how?
        return 0
        ;;
     -t|--timeout)
        COMPREPLY=($( compgen -W "1 2 3 4 5 6 7 8 9 10 15 20 30 40 60 90 120 180" -- "${cur}"))
        return 0
        ;;
     -b|--batch|--batch-size)
        COMPREPLY=($(compgen -W "1 2 3 4 5 6 7 8 9 10 15 20 30 40 50 60 70 80 90 100 120 150 200" -- "${cur}"))
        return 0
        ;;
     -N|--nodegroup)
        _salt_compreply_lines "${cur}" < <(_salt_get_nodegroups)
        return 0
     ;;
    esac

    _salt_coms=$(_salt_get_coms remote)

    all="${opts} ${_salt_coms}"
    COMPREPLY=( $(compgen -W "${all}" -- "${cur}") )
    # If there are still dots in the suggestion, do not append space
    _salt_nospace

  return 0
}

complete -F _salt salt


_saltkey(){
    local cur prev opts pprev ppprev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    opts="-c --config-dir= -h --help --version --versions-report -q --quiet \
          -y --yes --gen-keys= --gen-keys-dir= --keysize= --key-logfile= \
          -l --list= -L --list-all -a --accept= -A --accept-all \
          -r --reject= -R --reject-all -p --print= -P --print-all \
          -d --delete= -D --delete-all -f --finger= -F --finger-all \
          --out=pprint --out=yaml --out=overstatestage --out=json --out=raw \
          --out=highstate --out=key --out=txt --no-color --out-indent= "
    if [ ${COMP_CWORD} -gt 2 ]; then
        pprev="${COMP_WORDS[COMP_CWORD-2]}"
    fi
    if [ ${COMP_CWORD} -gt 3 ]; then
        ppprev="${COMP_WORDS[COMP_CWORD-3]}"
    fi
    _salt_init_config
    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
        _salt_nospace
        return 0
    fi

    if [ "${cur}" = "=" ] && [[ "${prev}" == --* ]]; then
       cur=""
    fi
    if [ "${prev}" = "=" ] && [[ "${pprev}" == --* ]]; then
       prev="${pprev}"
    fi

    case "${prev}" in
     -a|--accept)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys un rej)
        return 0
      ;;
     -r|--reject)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys acc)
        return 0
        ;;
     -d|--delete)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys acc un rej)
        return 0
        ;;
     -c|--config-dir)
        COMPREPLY=($(compgen -d -- "${cur}"))
        return 0
        ;;
     --keysize)
        COMPREPLY=($(compgen -W "2048 3072 4096 5120 6144" -- "${cur}"))
        return 0
        ;;
     --gen-keys)
        return 0
        ;;
     --gen-keys-dir)
        COMPREPLY=($(compgen -d -- "${cur}"))
        return 0
        ;;
     -p|--print)
        _salt_compreply_lines "${cur}" < <(_salt_get_keys acc un rej)
        return 0
     ;;
     -l|--list)
        COMPREPLY=($(compgen -W "pre un acc accepted unaccepted rej rejected all" -- "${cur}"))
        return 0
     ;;
     --accept-all)
        return 0
     ;;
    esac
    COMPREPLY=($(compgen -W "${opts} " -- "${cur}"))
    _salt_nospace
    return 0
}

complete -F _saltkey salt-key

_saltcall(){
    local cur prev opts _salt_coms pprev ppprev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    opts="-h --help -d --doc --documentation --version --versions-report \
          -m --module-dirs= -g --grains --return= --local -c --config-dir= -l --log-level= \
          --out=pprint --out=yaml --out=overstatestage --out=json --out=raw \
          --out=highstate --out=key --out=txt --no-color --out-indent= "
    if [ ${COMP_CWORD} -gt 2 ]; then
        pprev="${COMP_WORDS[COMP_CWORD-2]}"
    fi
    if [ ${COMP_CWORD} -gt 3 ]; then
        ppprev="${COMP_WORDS[COMP_CWORD-3]}"
    fi
    _salt_init_config
    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
        _salt_nospace
        return 0
    fi

    if [ "${cur}" = "=" ] && [[ ${prev} == --* ]]; then
       cur=""
    fi
    if [ "${prev}" = "=" ] && [[ ${pprev} == --* ]]; then
       prev="${pprev}"
    fi

    case ${prev} in
        -m|--module-dirs|-c|--config-dir)
                COMPREPLY=( $(compgen -d -- "${cur}" ))
                return 0
                ;;
        -l|--log-level)
                COMPREPLY=( $(compgen -W "info none garbage trace warning error debug" -- "${cur}"))
                return 0
                ;;
        -g|--grains)
                return 0
                ;;
    esac

    # the first word after salt-call is a function too, so no special
    # case for it: options and functions are offered everywhere
    _salt_coms=$(_salt_get_coms local)

    COMPREPLY=( $(compgen -W "${opts} ${_salt_coms}" -- "${cur}" ))
    # If there are still dots in the suggestion, do not append space
    _salt_nospace
    return 0
}

complete -F _saltcall salt-call


_saltcp(){
    local cur prev opts key prefix pprev ppprev _salt_cdir
    local -a _salt_c_args
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    if [ ${COMP_CWORD} -gt 2 ]; then
        pprev="${COMP_WORDS[COMP_CWORD-2]}"
    fi
    if [ ${COMP_CWORD} -gt 3 ]; then
        ppprev="${COMP_WORDS[COMP_CWORD-3]}"
    fi
    _salt_init_config
    opts="-t --timeout= -s --static -b --batch= --batch-size= \
          -h --help --version --versions-report -c --config-dir= \
          -E --pcre -L --list -G --grain --grain-pcre -N --nodegroup \
          -R --range -C --compound -I --pillar \
          --out=pprint --out=yaml --out=overstatestage --out=json --out=raw \
          --out=highstate --out=key --out=txt --no-color --out-indent= "
    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
        _salt_nospace
        return 0
    fi

    if [ "${cur}" = "=" ] && [[ "${prev}" == --* ]]; then
       cur=""
    fi
    if [ "${prev}" = "=" ] && [[ "${pprev}" == --* ]]; then
       prev=${pprev}
    fi

    case ${prev} in
        salt-cp)
            COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
            _salt_compreply_lines "${cur}" < <(_salt_get_keys acc)
            _salt_nospace
            return 0
            ;;
        -t|--timeout)
            # those numbers are just a hint
            COMPREPLY=($(compgen -W "2 3 4 8 10 15 20 25 30 40 60 90 120 180 240 300" -- "${cur}" ))
            return 0
            ;;
    -E|--pcre)
            _salt_compreply_lines "${cur}" < <(_salt_get_keys acc)
            return 0
            ;;
    -L|--list)
            # comma separated list: complete the last element and skip the
            # minions that are already listed
            prefix=""
            [[ "${cur}" == *,* ]] && prefix="${cur%,*},"
            while IFS= read -r key; do
                [ -n "${key}" ] || continue
                [[ ",${prefix}" == *",${key},"* ]] && continue
                [[ "${key}" == "${cur##*,}"* ]] && COMPREPLY+=("${prefix}${key}")
            done < <(_salt_get_keys acc)
            return 0
            ;;
    -G|--grain|--grain-pcre)
            _salt_compreply_lines "${cur}" < <(_salt_get_grains)
            _salt_nospace
            return 0
            ;;
    -N|--nodegroup)
            _salt_compreply_lines "${cur}" < <(_salt_get_nodegroups)
            return 0
            ;;
    # FIXME
    -R|--range)
            # FIXME ??
            return 0
            ;;
    -C|--compound)
            # FIXME ??
            return 0
            ;;
    -c|--config-dir)
            COMPREPLY=($(compgen -d -- "${cur}"))
            return 0
            ;;
    esac

   # default is using opts:
   COMPREPLY=( $(compgen -W "${opts}" -- "${cur}") )
   _salt_nospace
}

complete -F _saltcp salt-cp


# Roster files go through the Salt renderer system (#!py, #!jinja|yaml, ...)
# and other roster backends (ansible, sshconfig, scan, ...) compute their
# targets at runtime, so the host list is resolved by Salt itself.
_salt_ssh_hosts(){
    # $1 = config dir, $2 = roster file, $3 = roster backend (may be empty)
    _salt_py_query salt-ssh ssh-hosts '
import salt.config, salt.roster
opts = salt.config.master_config(sys.argv[1] + "/master")
opts["roster_file"] = sys.argv[2]
roster = salt.roster.Roster(opts, sys.argv[3] or opts.get("roster") or "flat")
print("\n".join(sorted(roster.targets("*", "glob"))))
' "$1" "$2" "$3"
}

_saltssh(){
    local cur prev opts i word cdir roster_file roster_backend prefix=""
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    opts="-h --help --version --versions-report -c --config-dir= \
          -l --log-level= --log-file= --log-file-level= \
          -r --raw --raw-shell --roster= --roster-file= --refresh --refresh-cache \
          --max-procs= --extra-filerefs= -v --verbose -s --static -w --wipe \
          -W --rand-thin-dir -t --regen-thin --thin --relenv --pre-flight \
          --ssh-option= --priv= --priv-passwd= -i --ignore-host-keys --no-host-keys \
          --user= --passwd= --askpass --key-deploy --identities-only --sudo \
          --update-roster --scan-ports= --scan-timeout= --jid= \
          -E --pcre -L --list -G --grain -P --grain-pcre -N --nodegroup -R --range \
          --out=pprint --out=yaml --out=json --out=raw --out=highstate --out=txt \
          --no-color --out-indent= "

    cdir="$(_salt_opt_value -c --config-dir)"
    : "${cdir:=/etc/salt}"
    roster_file="$(_salt_opt_value --roster-file)"
    : "${roster_file:=${cdir}/roster}"
    roster_backend="$(_salt_opt_value --roster)"

    # find a target: options listed with "=" in opts take a value, which may
    # be in the next word ("--opt value") or after "=" ("--opt=value")
    local have_target=0 skip=0
    for ((i=1; i<COMP_CWORD; i++)); do
        word="${COMP_WORDS[i]}"
        if [ ${skip} -eq 1 ]; then
            skip=0
            [ "${word}" = "=" ] && skip=1
            continue
        fi
        case "${word}" in
            -c|-l|=) skip=1 ;;
            --*)
                [[ " ${opts} " == *" ${word}="* ]] && skip=1 ;;
            -*) ;;
            *) have_target=1; break ;;
        esac
    done

    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
        _salt_nospace
        return 0
    fi

    if [ "${cur}" = "=" ] && [[ "${prev}" == --* ]]; then
       cur=""
    fi
    if [ "${prev}" = "=" ] && [[ "${COMP_WORDS[COMP_CWORD-2]}" == --* ]]; then
       prev="${COMP_WORDS[COMP_CWORD-2]}"
    fi

    case "${prev}" in
        -c|--config-dir)
            COMPREPLY=($(compgen -d -- "${cur}"))
            return 0
            ;;
        --roster-file|--priv|--log-file)
            COMPREPLY=($(compgen -f -- "${cur}"))
            return 0
            ;;
        --roster)
            COMPREPLY=($(compgen -W "flat ansible cache dir range scan sshconfig sshknownhosts" -- "${cur}"))
            return 0
            ;;
        -l|--log-level|--log-file-level)
            COMPREPLY=($(compgen -W "all garbage trace debug profile info warning error critical quiet" -- "${cur}"))
            return 0
            ;;
        -L|--list)
            # comma separated list: complete the last element
            [[ "${cur}" == *,* ]] && prefix="${cur%,*},"
            _salt_compreply_lines "${cur##*,}" "${prefix}" \
                < <(_salt_ssh_hosts "${cdir}" "${roster_file}" "${roster_backend}")
            return 0
            ;;
        salt-ssh|-E|--pcre)
            _salt_compreply_lines "${cur}" \
                < <(echo "'*'"; _salt_ssh_hosts "${cdir}" "${roster_file}" "${roster_backend}")
            return 0
            ;;
    esac

    # salt-ssh [options] '<target>' <function> [arguments]: offer hosts until
    # the first positional word (the target) is on the command line
    if [ "${have_target}" -eq 0 ]; then
        _salt_compreply_lines "${cur}" \
            < <(echo "'*'"; _salt_ssh_hosts "${cdir}" "${roster_file}" "${roster_backend}")
        return 0
    fi
    COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
    _salt_nospace
    return 0
}

complete -F _saltssh salt-ssh
