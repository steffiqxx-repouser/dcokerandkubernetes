# Linux commands for folders under `/root`

> These examples treat “root folder” as `/root` (the root user's home directory), not the filesystem root `/`. Review paths and permissions before running commands. Use `sudo` if your current account does not have access.

## 1. List all folders under `/root`

```bash
sudo find /root -type d -print
```

This lists `/root` itself and all subdirectories recursively.

## 2. Find files with a `.conf` extension

```bash
sudo find /root -type f -regextype posix-extended -regex '.*/[^/]*\.conf' -print
```

The regular expression is `'.*/[^/]*\.conf'`: it matches any file path whose filename can start with anything and ends in `.conf`.

## 3. Add read/write permissions to directories under `/root`

```bash
sudo find /root -type d -exec chmod u+rwX {} +
```

This adds read and write permissions for the owning user to `/root` and its directories, while retaining existing permissions. `X` adds execute/search permission to directories so they remain accessible; it does not add execute permission to regular files. This command does not change permissions for regular files or other users/groups.

**Caution:** Permission changes under `/root` can affect access and system administration. Confirm the target path and intended owner before running it.
