# Cubby for Home Assistant

Parental controls for a self-hosted Cubby server.

## Install

### With HACS

1. In HACS, open the menu and choose Custom repositories.
2. Add `https://github.com/sambarlick/cubby-ha` with the type Integration.
3. Download Cubby, then restart Home Assistant.

### By hand

1. Copy `custom_components/cubby` into your config's `custom_components` folder.
2. Restart Home Assistant.

## Set up

1. Go to Settings > Devices & services > Add integration > Cubby.
2. Enter Cubby's address and the `HA_TOKEN` value from its `.env` file.

Each child appears as a device. Children added or removed in Cubby follow within 30 seconds.

## What each child gets

| Entity | Notes |
|---|---|
| Time left | Minutes usable today. 0 when closed or used up. With no limit, counts to closing time |
| Time used today, Learning today | Minutes |
| Status | Open, paused, time used up, closed, not open yet |
| Playing | On while a game or site is open |
| Pause | Switch |
| Add 15 / Add 30 minutes | Today only |
| Weekday limit, Weekend limit | Minutes. 0 means no limit |
| Opens, Closes | Opening hours. Opens has to be before Closes |
| Learning before games | Minutes. 0 turns it off |

## Action: `cubby.add_time`

```yaml
action: cubby.add_time
data:
  device_id: YOUR_DEVICE_ID
  minutes: 10
```

Extra time also works outside opening hours.
