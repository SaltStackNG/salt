.. image:: https://img.shields.io/github/license/SaltStackNG/salt
   :alt: License: Apache v2.0
   :target: https://github.com/SaltStackNG/salt/blob/master/LICENSE

============
SaltStack NG
============

SaltStack NG is an independent open source fork of `Salt`_, the event-driven
infrastructure automation and configuration management engine.

The fork exists to fix bugs faster, develop new functionality and accept useful
community contributions, including changes not (yet) accepted upstream. It
stays as close as possible to upstream Salt and regularly merges upstream
releases.

* `Open an issue`_ (bug report, feature request, etc.)
* `Latest Salt documentation`_

.. important::
   SaltStack NG is **not** affiliated with, endorsed by or sponsored by the
   Salt Project, VMware or Broadcom. Salt and SaltStack are trademarks of
   their respective owners and are used here only to identify the software
   this project is derived from.


Drop-in replacement
===================
SaltStack NG is intended as a drop-in replacement for upstream Salt:

* the same Python namespace (``salt``), package names (``salt-master``,
  ``salt-minion``, ``salt-ssh``, ``salt-api``, ...), CLI commands and system
  services;
* the same configuration paths, data layout and authentication keys;
* full backward compatibility with the corresponding upstream release: SLS,
  Pillar, Grains, formulas, extensions, execution and state modules,
  configuration, CLI, API and protocols.

Compatibility is verified by automated tests rather than assumed. Installing
SaltStack NG side by side with upstream Salt is not supported.


Versioning
==========
SaltStack NG versions follow ``UPSTREAM_MAJOR+1000.UPSTREAM_MINOR.NG_REVISION``:

============  ==============  =================================
Upstream      SaltStack NG    Meaning
============  ==============  =================================
3008.8        4008.8.0        First release on this upstream base
3008.8        4008.8.1        Next SaltStack NG release
3009.0        4009.0.0        New upstream base
============  ==============  =================================

Salt itself keeps reporting the upstream version it is based on, so
deprecations, grains and version checks in formulas and extensions behave
exactly as with upstream Salt. The SaltStack NG version is reported next to it:

.. code-block:: console

   $ salt-call --version
   salt-call 3009.0 (Potassium) / SaltStack NG 4009.0.0

It is also available in ``--versions-report``, the ``ngversion`` and
``ngversioninfo`` grains, and as the version of the DEB and RPM packages.


Changelogs
==========
* `NG-CHANGELOG.md <NG-CHANGELOG.md>`_ lists the changes made in SaltStack NG.
* `CHANGELOG.md <CHANGELOG.md>`_ is the upstream Salt changelog, kept unchanged.


About Salt
==========
Built on Python, Salt is an event-driven automation tool and framework to
deploy, configure, and manage complex IT systems. Use Salt to automate common
infrastructure administration tasks and ensure that all the components of your
infrastructure are operating in a consistent desired state.

Salt has many possible uses, including configuration management, which involves:

* Managing operating system deployment and configuration.
* Installing and configuring software applications and services.
* Managing servers, virtual machines, containers, databases, web servers,
  network devices, and more.
* Ensuring consistent configuration and preventing configuration drift.

Salt is ideal for configuration management because it is pluggable,
customizable, and plays well with many existing technologies. Salt enables you
to deploy and manage applications that use any tech stack running on nearly any
operating system, including different types of network devices such as switches
and routers from a variety of vendors.

In addition to configuration management Salt can also:

* Automate and orchestrate routine IT processes, such as common required tasks
  for scheduled server downtimes or upgrading operating systems or applications.
* Create self-aware, self-healing systems that can automatically respond to
  outages, common administration problems, or other important events.

.. note::
   When using ``salt-cloud -p`` with a profile, pass only the VM name on the
   command line. Specify VM attributes (memory, cpu, vcpu, etc.) in the profile
   configuration, not as command-line arguments.


Download and install
====================
SaltStack NG packages are distributed from the project's own package
repositories, which are not published yet. Until then, SaltStack NG can be
installed from source.


Documentation
=============
SaltStack NG inherits the Salt documentation, which applies to it unless
stated otherwise in this repository:

* `The Salt install guide <https://docs.saltproject.io/salt/install-guide/en/latest/index.html>`_
* `The Salt user guide <https://docs.saltproject.io/salt/user-guide/en/latest/>`_
* `Latest Salt documentation`_


Technical support
=================
Report bugs or problems with SaltStack NG by opening an issue:
`<https://github.com/SaltStackNG/salt/issues>`_

Please do not report SaltStack NG problems to the upstream Salt Project.


Security
========
A security policy for SaltStack NG has not been defined yet. Vulnerabilities
that also affect upstream Salt should be reported to the Salt Project as
described in their `security policy <https://github.com/saltstack/salt/blob/master/SECURITY.md>`_.


Contributing
============
Contributions are accepted through pull requests to
`SaltStackNG/salt <https://github.com/SaltStackNG/salt>`_. Every change needs
automated tests and must keep backward compatibility with upstream Salt.
Changes are recorded as entries in ``NG-changelog/``. Where possible,
improvements are also submitted upstream.


License
=======
SaltStack NG, like Salt, is licensed under the Apache 2.0 license. See the
`LICENSE <LICENSE>`_ file for the full text and `NOTICE <NOTICE>`_ for
attributions. The original authorship and copyright notices of Salt are
preserved.

.. _Salt: https://github.com/saltstack/salt
.. _Latest Salt documentation: https://docs.saltproject.io/en/latest/
.. _Open an issue: https://github.com/SaltStackNG/salt/issues/new/choose
