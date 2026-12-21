# Snowride

Snowride is a command-line tool that recommends a snowboard from rider fit, resort, and weather.

## Setup

```bash
cd snowride
python3 -m pip install -e .
```

## Run

```bash
python3 -m snowride
```

If your Python scripts directory is on `PATH`, you can also run:

```bash
snowride
```

The CLI asks for:

- units: imperial or metric
- height, weight, and boot size
- skill: beginner, intermediate, advanced, expert
- riding style: all-mountain, park, powder
- resort or location
- date

It then looks up the mountain, collects weather and snow conditions, and prints a board type, size range, and three named boards.

## Data

- Resort lookup: [SkiForecast](https://skiforecast.app/developers), with [OpenStreetMap Nominatim](https://nominatim.openstreetmap.org/) when you enter a town or city
- Weather: [Open-Meteo](https://open-meteo.com/) at mid-mountain elevation
- Snow outlook: SkiForecast
- Current snow report, when available: [PowderCow](https://powdercow.com/)

Credit those sources if you reuse their data. Open-Meteo's free API is for non-commercial use.

## Catalog

`snowride/boards.json` is a small starter catalog. Length, waist width, and rider-weight ranges follow published manufacturer size charts. Flex and profile are simplified for matching.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
