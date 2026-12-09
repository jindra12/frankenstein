# Recovery and rollback

Bootstrap modules change no firmware, partitions, firewall, SSH, router, kernel
or system services. Runtime files live under ignored `.oracle/`. Preserve logs
and reports before removing installation files. Stop runtimes before removing
their files. Back up contexts and weights before deleting them.

Re-run `./install.sh --resume COMPONENT` after interruptions; archives are
rechecked. Never update a checksum lock merely to match a failed download.
Git does not roll back system changes. Future system modules must preserve
original configuration backups before marking themselves validated. LVM growth
cannot be reversed by Git; do not attempt an online root filesystem shrink.
