Update Cubby from Home Assistant.

## New

- A Server device with an update entity. It shows the version Cubby is running and when new images are waiting, with Install to update straight away
- Install shows as in progress while Cubby restarts on its new images

Needs `UPDATE_TOKEN` in Cubby's `.env` and the current `compose.yaml` to install. Without them, the entity shows the version only.

## Also in this version

- Category time sensors with 7 days of history, category pause switches, Level and Time limit drop-downs, and play and break number boxes (from 1.2.0, if you haven't installed it)
