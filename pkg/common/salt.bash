# TODO: check if --config|-c was used and use configured config file for queries
# TODO: solve somehow completion for  salt -G pythonversion:[tab]
#       (not sure what to do with lists)
# TODO: --range[tab] --   how?
# TODO: --compound[tab] -- how?
# TODO: use history to extract some words, esp. if ${cur} is empty
# TODO: TEST EVERYTHING a lot
# TODO: is it ok to use '--timeout 2' ?


_salt_get_grains(){
    if [ "$1" = 'local' ] ; then
        salt-call --log-level=error --out=txt -- grains.ls | sed  's/^.*\[//' | tr -d ",']" |sed 's:\([a-z0-9]\) :\1\: :g'
    else
      salt '*' --timeout 2 --hide-timeout --log-level=error --out=txt -- grains.ls | sed  's/^.*\[//' | tr -d ",']" |sed 's:\([a-z0-9]\) :\1\: :g'
    fi
}

_salt_get_grain_values(){
    if [ "$1" = 'local' ] ; then
        salt-call --log-level=error --out=txt -- grains.item $1 |sed 's/^\S*:\s//' |grep -v '^\s*$'
    else
        salt '*' --timeout 2 --hide-timeout --log-level=error --out=txt -- grains.item $1 |sed 's/^\S*:\s//' |grep -v '^\s*$'
    fi
}

_salt_get_keys(){
    for type in $*; do
      # remove header from data:
      salt-key --no-color -l $type | tail -n+2
    done
}

_salt_list_functions(){
    # salt-call: get all functions on this minion
    # salt: get all functions on all minions
    # sed: remove all array overhead and convert to newline separated list
    # sort: chop out doubled entries, so overhead is minimal later during actual completion
    if [ "$1" = 'local' ] ; then
        salt-call --log-level=quiet --out=txt -- sys.list_functions \
          | sed "s/^.*\[//;s/[],']//g;s/ /\n/g" \
          | sort -u
    else
        salt '*' --timeout 2 --hide-timeout --log-level=quiet --out=txt -- sys.list_functions \
          | sed "s/^.*\[//;s/[],']//g;s/ /\n/g" \
          | sort -u
    fi
}

_salt_get_coms() {
    CACHE_DIR="$HOME/.cache/salt-${1}-comp-cache_functions"
    local _salt_cache_functions=${SALT_COMP_CACHE_FUNCTIONS:=$CACHE_DIR}
    local _salt_cache_timeout=${SALT_COMP_CACHE_TIMEOUT:='last hour'}

    if [ ! -d "$(dirname ${_salt_cache_functions})" ]; then
        mkdir -p "$(dirname ${_salt_cache_functions})"
    fi

    # Regenerate cache if timed out
    if [[ "$(stat --format=%Z ${_salt_cache_functions} 2>/dev/null)" -lt "$(date --date="${_salt_cache_timeout}" +%s)" ]]; then
	_salt_list_functions $1 > "${_salt_cache_functions}"
    fi

    # filter results, to only print the part to next dot (or end of function)
    sed 's/^\('${cur}'\(\.\|[^.]*\)\)\?.*/\1/' "${_salt_cache_functions}" | sort -u
}

_salt(){

    local cur prev opts _salt_grains _salt_coms pprev ppprev
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    if [ ${COMP_CWORD} -gt 2 ]; then
        pprev="${COMP_WORDS[COMP_CWORD-2]}"
    fi
    if [ ${COMP_CWORD} -gt 3 ]; then
        ppprev="${COMP_WORDS[COMP_CWORD-3]}"
    fi

    opts="-h --help -d --doc --documentation --version --versions-report -c \
          --config-dir= -v --verbose -t --timeout= -s --static -b --batch= \
          --batch-size= -E --pcre -L --list -G --grain --grain-pcre -N \
          --nodegroup -R --range -C --compound -I --pillar \
          --return= -a --auth= --eauth= --extended-auth= -T --make-token -S \
          --ipcidr --out=pprint --out=yaml --out=overstatestage --out=json \
          --out=raw --out=highstate --out=key --out=txt --no-color --out-indent= "

    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- ${cur}))
        return 0
    fi

    # 2 special cases for filling up grain values
    case "${pprev}" in
    -G|--grain|--grain-pcre)
    if [ "${cur}" = ":" ]; then
        COMPREPLY=($(compgen -W "`_salt_get_grain_values ${prev}`"))
        return 0
    fi
    ;;
    esac
    case "${ppprev}" in
    -G|--grain|--grain-pcre)
        if [ "${prev}" = ":" ]; then
        COMPREPLY=( $(compgen -W "`_salt_get_grain_values ${pprev}`" -- ${cur}) )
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

     -c|--config)
        COMPREPLY=($(compgen -f -- ${cur}))
        return 0
        ;;
     salt)
        COMPREPLY=($(compgen -W "\'*\' ${opts} $(_salt_get_keys acc)" -- ${cur}))
        return 0
        ;;
     -E|--pcre)
        COMPREPLY=($(compgen -W "$(_salt_get_keys acc)" -- ${cur}))
        return 0
        ;;
     -G|--grain|--grain-pcre)
        COMPREPLY=($(compgen -W "$(_salt_get_grains)" -- ${cur}))
        return 0
        ;;
     -C|--compound)
        COMPREPLY=() # TODO: finish this one? how?
        return 0
        ;;
     -t|--timeout)
        COMPREPLY=($( compgen -W "1 2 3 4 5 6 7 8 9 10 15 20 30 40 60 90 120 180" -- ${cur}))
        return 0
        ;;
     -b|--batch|--batch-size)
        COMPREPLY=($(compgen -W "1 2 3 4 5 6 7 8 9 10 15 20 30 40 50 60 70 80 90 100 120 150 200"))
        return 0
        ;;
     -N|--nodegroup)
        MASTER_CONFIG='/etc/salt/master'
        COMPREPLY=($(compgen -W "`awk -F ':'  'BEGIN {print_line = 0};  /^nodegroups/ {print_line = 1;getline } print_line && /^  */ {print $1} /^[^ ]/ {print_line = 0}' <${MASTER_CONFIG}`" -- ${cur}))
        return 0
     ;;
    esac

    _salt_coms=$(_salt_get_coms remote)

    # If there are still dots in the suggestion, do not append space
    grep "^${cur}.*\." "${_salt_coms}" &>/dev/null && compopt -o nospace

    all="${opts} ${_salt_coms}"
    COMPREPLY=( $(compgen -W "${all}" -- ${cur}) )

  return 0
}

complete -F _salt salt


_saltkey(){
    local cur prev opts prev pprev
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
    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- ${cur}))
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
        COMPREPLY=($(compgen -W "$(_salt_get_keys un rej)" -- ${cur}))
        return 0
      ;;
     -r|--reject)
        COMPREPLY=($(compgen -W "$(_salt_get_keys acc)" -- ${cur}))
        return 0
        ;;
     -d|--delete)
        COMPREPLY=($(compgen -W "$(_salt_get_keys acc un rej)" -- ${cur}))
        return 0
        ;;
     -c|--config)
        COMPREPLY=($(compgen -f -- ${cur}))
        return 0
        ;;
     --keysize)
        COMPREPLY=($(compgen -W "2048 3072 4096 5120 6144" -- ${cur}))
        return 0
        ;;
     --gen-keys)
        return 0
        ;;
     --gen-keys-dir)
        COMPREPLY=($(compgen -d -- ${cur}))
        return 0
        ;;
     -p|--print)
        COMPREPLY=($(compgen -W "$(_salt_get_keys acc un rej)" -- ${cur}))
        return 0
     ;;
     -l|--list)
        COMPREPLY=($(compgen -W "pre un acc accepted unaccepted rej rejected all" -- ${cur}))
        return 0
     ;;
     --accept-all)
        return 0
     ;;
    esac
    COMPREPLY=($(compgen -W "${opts} " -- ${cur}))
    return 0
}

complete -F _saltkey salt-key

_saltcall(){
    local cur prev opts _salt_coms pprev ppprev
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
    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- ${cur}))
        return 0
    fi

    if [ "${cur}" = "=" ] && [[ ${prev} == --* ]]; then
       cur=""
    fi
    if [ "${prev}" = "=" ] && [[ ${pprev} == --* ]]; then
       prev="${pprev}"
    fi

    case ${prev} in
        -m|--module-dirs)
                COMPREPLY=( $(compgen -d ${cur} ))
                return 0
                ;;
        -l|--log-level)
                COMPREPLY=( $(compgen -W "info none garbage trace warning error debug" -- ${cur}))
                return 0
                ;;
        -g|grains)
                return 0
                ;;
        salt-call)
                COMPREPLY=($(compgen -W "${opts}" -- ${cur}))
                return 0
                ;;
    esac

    _salt_coms=$(_salt_get_coms local)

    # If there are still dots in the suggestion, do not append space
    grep "^${cur}.*\." "${_salt_coms}" &>/dev/null && compopt -o nospace

    COMPREPLY=( $(compgen -W "${opts} ${_salt_coms}" -- ${cur} ))
    return 0
}

complete -F _saltcall salt-call


_saltcp(){
    local cur prev opts target prefpart postpart helper filt pprev ppprev
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    opts="-t --timeout= -s --static -b --batch= --batch-size= \
          -h --help --version --versions-report -c --config-dir= \
          -E --pcre -L --list -G --grain --grain-pcre -N --nodegroup \
          -R --range -C --compound -I --pillar \
          --out=pprint --out=yaml --out=overstatestage --out=json --out=raw \
          --out=highstate --out=key --out=txt --no-color --out-indent= "
    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- ${cur}))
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
            COMPREPLY=($(compgen -W "${opts} $(_salt_get_keys acc)" -- ${cur}))
            return 0
            ;;
        -t|--timeout)
            # those numbers are just a hint
            COMPREPLY=($(compgen -W "2 3 4 8 10 15 20 25 30 40 60 90 120 180 240 300" -- ${cur} ))
            return 0
            ;;
    -E|--pcre)
            COMPREPLY=($(compgen -W "$(_salt_get_keys acc)" -- ${cur}))
            return 0
            ;;
    -L|--list)
            # IMPROVEMENTS ARE WELCOME
            prefpart="${cur%,*},"
            postpart=${cur##*,}
            filt="^\($(echo ${cur}| sed 's:,:\\|:g')\)$"
            helper=($(_salt_get_keys acc | grep -v "${filt}" | sed "s/^/${prefpart}/"))
            COMPREPLY=($(compgen -W "${helper[*]}" -- ${cur}))
            return 0
            ;;
    -G|--grain|--grain-pcre)
            COMPREPLY=($(compgen -W "$(_salt_get_grains)" -- ${cur}))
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
    -c|--config)
            COMPREPLY=($(compgen -f -- ${cur}))
            return 0
            ;;
    esac

   # default is using opts:
   COMPREPLY=( $(compgen -W "${opts}" -- ${cur}) )
}

complete -F _saltcp salt-cp


# Roster files go through the Salt renderer system (#!py, #!jinja|yaml, ...)
# and other roster backends (ansible, sshconfig, scan, ...) compute their
# targets at runtime, so the host list is resolved by Salt itself.
# Results are cached for a minute because a roster may run arbitrary code.
# Errors of the last failed resolution are kept in
# ${XDG_STATE_HOME:-~/.local/state}/salt/bash-completion.log
_salt_ssh_hosts(){
    # $1 = config dir, $2 = roster file, $3 = roster backend (may be empty)
    local py bin cache_dir cache key log tmp
    # use the interpreter Salt is installed into: the onedir keeps it in
    # <onedir>/bin/python3 next to the salt-ssh entry point (its scripts get
    # a "#!/bin/sh" shebang at build time), a venv or system install names
    # it in the shebang of salt-ssh
    bin="$(readlink -f "$(command -v salt-ssh)" 2>/dev/null)"
    py=""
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

    cache_dir="${XDG_RUNTIME_DIR:-/tmp}"
    key="$(printf '%s|%s|%s' "$1" "$2" "$3" | md5sum | cut -c1-16)"
    cache="${cache_dir}/salt-ssh-hosts-${UID}-${key}"
    if [ -s "${cache}" ] && [ $(( $(date +%s) - $(stat -c %Y "${cache}") )) -lt 60 ]; then
        cat "${cache}"
        return 0
    fi

    log="${XDG_STATE_HOME:-${HOME}/.local/state}/salt/bash-completion.log"
    mkdir -p "${log%/*}" 2>/dev/null || log=/dev/null
    tmp="$(mktemp "${cache}.XXXXXX" 2>/dev/null)" || return 0

    timeout 5 ${py} -c '
import logging, sys
logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stderr,
    format="%(asctime)s [%(name)s][%(levelname)s] %(message)s",
)
import salt.config, salt.roster
opts = salt.config.master_config(sys.argv[1] + "/master")
opts["roster_file"] = sys.argv[2]
roster = salt.roster.Roster(opts, sys.argv[3] or opts.get("roster") or "flat")
print("\n".join(sorted(roster.targets("*", "glob"))))
' "$1" "$2" "$3" >"${tmp}" 2>"${tmp}.err"
    local rc=$?

    # Roster.targets() logs render errors instead of raising, so a non-empty
    # stderr counts as a failure too: keep it in the log and do not cache
    if [ ${rc} -ne 0 ] || [ -s "${tmp}.err" ]; then
        {
            printf '=== %s salt-ssh completion (rc=%s) config_dir=%s roster_file=%s roster=%s\n' \
                "$(date '+%F %T')" "${rc}" "$1" "$2" "${3:-<config>}"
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

# fill COMPREPLY with the roster hosts matching ${cur} plus the quoted "*"
# target; "*" stays out of compgen, which would expand it to file names
_salt_ssh_complete_targets(){
    local h
    COMPREPLY=()
    while IFS= read -r h; do
        [ -n "${h}" ] && COMPREPLY+=("${h}")
    done < <(compgen -W "$(_salt_ssh_hosts "$1" "$2" "$3")" -- "${cur}")
    [[ "'*'" == "${cur}"* ]] && COMPREPLY+=("'*'")
}

_saltssh(){
    local cur prev opts i word cdir="" roster_file="" roster_backend="" prefix=""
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

    # options already on the command line; "--opt=value" is split by bash
    # into "--opt" "=" "value"
    cdir=/etc/salt
    for ((i=1; i<COMP_CWORD; i++)); do
        word="${COMP_WORDS[i+1]}"
        if [ "${word}" = "=" ]; then
            word="${COMP_WORDS[i+2]}"
            [ $((i+2)) -ge ${COMP_CWORD} ] && continue
        elif [ $((i+1)) -ge ${COMP_CWORD} ]; then
            continue
        fi
        case "${COMP_WORDS[i]}" in
            -c|--config-dir) cdir="${word}" ;;
            --roster-file)   roster_file="${word}" ;;
            --roster)        roster_backend="${word}" ;;
        esac
    done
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

    cdir="${cdir/#\~/${HOME}}"
    roster_file="${roster_file/#\~/${HOME}}"
    : "${roster_file:=${cdir}/roster}"

    if [[ "${cur}" == -* ]] ; then
        COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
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
            prefix=""
            [[ "${cur}" == *,* ]] && prefix="${cur%,*},"
            COMPREPLY=($(compgen -P "${prefix}" -W "$(_salt_ssh_hosts "${cdir}" "${roster_file}" "${roster_backend}")" -- "${cur##*,}"))
            return 0
            ;;
        salt-ssh|-E|--pcre)
            _salt_ssh_complete_targets "${cdir}" "${roster_file}" "${roster_backend}"
            return 0
            ;;
    esac

    # salt-ssh [options] '<target>' <function> [arguments]: offer hosts until
    # the first positional word (the target) is on the command line
    if [ "${have_target}" -eq 0 ]; then
        _salt_ssh_complete_targets "${cdir}" "${roster_file}" "${roster_backend}"
        return 0
    fi
    COMPREPLY=($(compgen -W "${opts}" -- "${cur}"))
    return 0
}

complete -F _saltssh salt-ssh
