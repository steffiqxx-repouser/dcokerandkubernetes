# Linux and Ubuntu/WSL command reference

Practical examples for user accounts, network inspection, log monitoring, file searches, and systemd services on Ubuntu Linux and Ubuntu on WSL.

> **Safety:** Account and service-management commands change system state. Review the username, group, service, and paths before running them. Use `sudo` only when needed. These examples do not remove a user's home directory unless explicitly stated.

## User account management

Create a user and prompt for its password interactively:

```bash
sudo useradd --create-home --shell /bin/bash alice
sudo passwd alice
```

Add an existing user to an additional group (the `-a` option preserves existing supplementary group memberships):

```bash
sudo usermod --append --groups docker alice
```

Change an existing user's login shell:

```bash
sudo usermod --shell /bin/bash alice
```

Lock or unlock an account:

```bash
sudo usermod --lock alice
sudo usermod --unlock alice
```

Delete a user account but leave its home directory and files in place:

```bash
sudo userdel alice
```

Only if you intentionally want to delete the user's home directory and mail spool as well, use `sudo userdel --remove alice`. Check for running processes and files the user owns before deleting an account. Avoid putting passwords directly in shell commands, where they may be recorded in shell history or process listings.

## Network inspection

Show configured network interfaces and IP addresses:

```bash
ip addr
```

Show listening TCP and UDP sockets, numeric addresses/ports, and associated processes (root privileges may be needed to see process details):

```bash
sudo ss -tulnp
```

## Follow logs and search text

Follow the system journal as new entries arrive; press `Ctrl+C` to stop:

```bash
sudo tail -f /var/log/syslog
```

Search a log file for lines containing a phrase, ignoring letter case and showing line numbers:

```bash
grep -in "error" /var/log/syslog
```

Combine `tail` and `grep` to follow only matching new log lines:

```bash
sudo tail -f /var/log/syslog | grep --line-buffered -i "error"
```

Find files by name under a chosen directory (replace `/var/log` and the pattern as appropriate):

```bash
sudo find /var/log -type f -name "*.log" -print
```

Find text in files under a directory using `grep`:

```bash
grep -RIn --include="*.conf" "needle" /etc
```

## Check and manage systemd services

Check the status of a service:

```bash
sudo systemctl status nginx
```

Start a service now:

```bash
sudo systemctl start nginx
```

Restart a service now:

```bash
sudo systemctl restart nginx
```

Replace `nginx` with the actual service name installed on your system. `start` and `restart` affect the current runtime; they do not by themselves enable a service to start at boot.

### WSL note

On WSL, `systemctl` works when the distribution is using systemd. Recent WSL versions support systemd when enabled in `/etc/wsl.conf`; after changing that setting, restart the WSL distribution. If systemd is not enabled, `systemctl` may report that the system was not booted with systemd. Network interface and service behavior can also differ from a full Ubuntu installation.
