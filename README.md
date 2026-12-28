# Boardcast

Boardcast is a command-line tool that recommends a snowboard from rider fit, resort, and weather.

## Setup

```bash
cd boardcast
python3 -m pip install -e .
```

## Run

```bash
python3 -m boardcast
```

If your Python scripts directory is on `PATH`, you can also run:

```bash
boardcast
```

You can also pass flags:

```bash
python3 -m boardcast \
  --units imperial \
  --height "5 10" \
  --weight 170 \
  --boot-system us-mens \
  --boot 10.5 \
  --skill intermediate \
  --style all-mountain \
  --place Breckenridge \
  --date 2026-12-21
```

If several resorts match `--place`, add `--resort 2` to pick one. With no flags, the CLI asks in two groups:

- Rider: units, height, weight, boot size, skill, and riding style
- Trip: resort or location, and date

It then looks up the mountain and prints conditions, the rider, a board type and size range, and three named boards.

## Data

- Resort lookup: [SkiForecast](https://skiforecast.app/developers), with [OpenStreetMap Nominatim](https://nominatim.openstreetmap.org/) when you enter a town or city
- Weather: [Open-Meteo](https://open-meteo.com/) at mid-mountain elevation
- Snow outlook: SkiForecast
- Current snow report, when available: [PowderCow](https://powdercow.com/)

Credit those sources if you reuse their data. Open-Meteo's free API is for non-commercial use.

## Catalog

`boardcast/boards.json` is a small starter catalog. Length, waist width, and rider-weight ranges follow published manufacturer size charts. Flex and profile are simplified for matching.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
