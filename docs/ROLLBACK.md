# Recovery and rollback

Inventory and CLI staging modules change no system settings. The administrative
system phase DOES expand root LVM when explicitly invoked with `--expand-root`,
adds swap, changes swappiness, adds render/video membership and enables Docker.
Runtime files live under ignored `.oracle/`. Preserve logs
and reports before removing installation files. Stop runtimes before removing
their files. Back up contexts and weights before deleting them.

Re-run `./install.sh --resume COMPONENT` after interruptions; archives are
rechecked. Never update a checksum lock merely to match a failed download.
Git does not roll back system changes. Future system modules must preserve
original configuration backups before marking themselves validated. LVM growth
cannot be reversed by Git; do not attempt an online root filesystem shrink.

System backups and logs are under `/var/lib/oracle`. To roll back swappiness,
restore the prior `90-oracle-memory.conf` if it existed; otherwise remove the
installer's file and set `sudo sysctl vm.swappiness=60` (measured original).
Review `/var/lib/oracle/backups/fstab` against the current fstab before restoring
it so subsequent changes are preserved. Disabling swap requires enough physical
RAM to hold its used pages; inspect `free -h` and `swapon --show` first. Once safe,
`sudo swapoff /swap-oracle`, remove only its fstab entry, and then remove its file.
Do not delete the original `/swap.img`.

Stop Docker only after checking for user workloads: `sudo docker ps -a`. The
installer granted no Docker-group privileges and created no containers. Remove
only packages you intend to uninstall; never run blanket apt autoremove as a
rollback. Group changes may affect other applications; review before removing.

Magnitude's original config, if present, is preserved at
`~/.magnitude/config.oracle-original.json` (may contain secrets; never commit).
Restore it only while the runtime is stopped. No public API binding was enabled.

ROCm configuration: `/etc/apt/sources.list.d/oracle-rocm.list`,
`/etc/apt/keyrings/oracle-amdrocm.gpg`, and
`/etc/apt/preferences.d/oracle-rocm`. Review installed packages against
`config/rocm-7.14.lock.json` before removal; removing a metapackage alone does not
remove its dependencies. Do not blanket-purge unrelated ROCm installations.
FastFlowLM is a separate `fastflowlm` package. Model data are separate.

NPU memlock configuration: `/etc/security/limits.d/90-oracle-ai.conf`.
An existing file is backed up as `/var/lib/oracle/original-ai-limits.conf`.
Restore the backup, or remove only the installer-created file, after stopping
NPU workloads. PAM changes apply to new sessions; existing limits remain until
the corresponding process/session exits. Systemd units need their own
`LimitMEMLOCK=infinity` when serving NPU inference.
