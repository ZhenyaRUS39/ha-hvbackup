# HvBackup for Home Assistant

[Русская инструкция](README.ru.md) · [Windows app](https://github.com/ZhenyaRUS39/HvBackup)

Monitor Hyper-V backups over MQTT. Each server has a status sensor and a connectivity indicator. Each VM has backup times, result, copy count, progress, disk and network capacity, problem sensors and a start button.

## Illustrated guides in Russian

| Guide | View | Download |
|---|---|---|
| Home Assistant setup, MQTT and the dashboard card (pages 5–6) | [PDF](custom_components/hvbackup/docs/02-HvBackup-Home-Assistant.pdf) | [HTML](https://github.com/ZhenyaRUS39/ha-hvbackup/raw/refs/heads/main/docs/02-HvBackup-Home-Assistant.html) |
| HvBackup for Windows, backups and recovery | [PDF](https://github.com/ZhenyaRUS39/HvBackup/blob/main/docs/01-HvBackup-Windows.pdf) | [HTML](https://github.com/ZhenyaRUS39/HvBackup/raw/refs/heads/main/docs/01-HvBackup-Windows.html) |

The card in this branch opens the bundled Home Assistant guide from the **Инструкция** link in its footer.

## From installation to your first schedule

![Setting up HvBackup, MQTT, the dashboard and a VM schedule](docs/screenshots/home-assistant.gif)

<img src="docs/screenshots/card.png" width="392" alt="Confirmed weekly schedule below the VM name"> <img src="docs/screenshots/interval.png" width="375" alt="Editing an interval while the weekly schedule remains active">

Screenshots use demo data. [Card YAML](docs/hvbackup-card.yaml) · [Storage](docs/screenshots/open.png) · [Manual controls](docs/screenshots/control.png) · [Weekly schedule](docs/screenshots/weekly.png) · [Running backup](docs/screenshots/running.png)

## Install

1. Set up MQTT in Home Assistant 2026.6 or newer. In HvBackup enable MQTT status publishing on the same broker. Give each host a unique topic such as `hvbackup/HV-01`.
2. In HACS open **Custom repositories**, add `https://github.com/ZhenyaRUS39/ha-hvbackup` as **Integration**, download HvBackup and restart Home Assistant. Alternatively copy `custom_components/hvbackup` into your configuration's `custom_components` folder.
3. Open **Settings → Devices & services → Add integration → HvBackup** and enter the base topic without `/status`. Repeat for other hosts. With HvBackup 1.25 and Home Assistant support enabled, confirm discovery instead. Version 1.24.1 supports manual setup without capacity readings.
4. Commands default to off. Enable them both in HvBackup and in integration options for remote control. Restrict MQTT publish access to the trusted host for status, availability, discovery, events and acknowledgements, and to authorized controllers for commands. Use TLS and per-client credentials. Restrict entity access to trusted users. Disable old duplicate scheduling automations before migration.

## Backup controls

Choose a VM to start an extra backup, schedule a one-shot run, stop an active job or remove a queued job. Stopping and queue removal target the job ID shown in the last status. Set a per-VM transfer limit in MB/s (0 disables throttling). Changes persist and also apply to transfers in progress. Hyper-V's native export stage cannot be throttled.

Use HvBackup 1.26.0 or newer and enable **Остановка, очередь и скорость** in its MQTT settings for the new commands. Allow the integration to publish to `command/stop`, `command/dequeue` and `command/speed` under the base topic. Older hosts still support immediate and timed backups. Refresh the dashboard after updating the integration and restarting Home Assistant.

## Native device controls (1.3.1)

Open **Settings → Devices & services → HvBackup** and select a VM. **Active schedule** reflects the latest rule reported by Windows. **Schedule edits** indicates pending changes. Manual actions, one-off dates and speed limits are grouped under Controls. One-off dates and limits take effect immediately.

Under Configuration choose **Frequency** first. Only weekly mode enables weekday switches. Daily and weekly modes use host time. Enable **Second backup** to set a distinct second time. Interval mode enables minutes (1–43,200). Choose interval and 60 minutes, then **Save schedule** to replace the current calendar schedule with hourly backups. Check the active schedule and next run. Each VM has one shared device-page draft until saved, discarded or Home Assistant restarts. Discard stale edits if the Windows rule changes.

## Per-VM schedules

Install [HvBackup 1.27.0](https://github.com/ZhenyaRUS39/HvBackup/releases/tag/v1.27.0). Enable publishing, MQTT starts and the separate **Разрешить менять расписания ВМ по MQTT** option. Enable commands in the integration. Allow the trusted client to publish to `command/rule` and `command/refresh` under the base topic.

In the card expand **Управление бэкапом**, refresh the Hyper-V inventory, select a VM and save its schedule. Recurring jobs run on Windows independently of HA. To refresh from an automation, target the server status sensor with `hvbackup.refresh_vms`. To save, use `hvbackup.set_schedule` with `vm` and `mode`: `off` (disables automatic backups including startup), `interval` (minutes 1–43200), `daily` or `weekly` (time and optional second in HH:MM host time, plus days for weekly, Monday 1 through Sunday 0).

## Optional dashboard

Add a JavaScript module resource `/hvbackup/hvbackup-card.js` in dashboard resources, refresh the browser and add a manual card. The card uses Russian labels. Omit entity for a server selector.

```yaml
type: custom:hvbackup-monitor
# entity: sensor.hvbackup_hv_01_status
```

Expand a VM to see free space per destination. Windows reports available bytes for the backup account on the SMB folder, subject to server quota reporting. Unknown capacity (including FTP) stays unknown. The low space flag includes temporary export storage and a 10% margin. Alerts also cover offline hosts (120 seconds), errors and overdue automated backups (default 48 hours).

Choose a browser-local date and time within a year for one-off runs. Each VM can have one pending run, which survives restart and can be moved or cancelled. HA must be running and the server online. A run missed by 90 seconds or more is skipped. The action `hvbackup.backup` targets the server status sensor and accepts `vm`, `action` (start, schedule, cancel) and `at` (Unix seconds for schedule). Acceptance confirms queueing only. Check the queue before retrying on timeout.
