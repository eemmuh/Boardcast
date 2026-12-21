# Snowride

Python CLI that recommends a snowboard from rider fit, resort, and weather.

## Principles

- Keep the code small and readable. Prefer the standard library.
- One logical change per commit.
- Use conventional commits: `<type>: <description>`.
- Allowed types include `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `style`, `perf`, `build`, and `ci`.

## Commands

```bash
python3 -m snowride
python3 -m snowride --help
python3 -m unittest discover -s tests -v
```

## Layout

- `snowride/cli.py` — prompts, flags, and output
- `snowride/recommend.py` — rider fit and scoring
- `snowride/boards.json` — starter catalog
- `snowride/apis.py` — resort, weather, and snow lookup
- `snowride/conditions.py` — weather to riding condition

## Data

Credit SkiForecast, Open-Meteo, PowderCow, and OpenStreetMap when reusing their data. Open-Meteo's free API is for non-commercial use.

Catalog specs should follow manufacturer size charts. Weight and waist width matter more than brand names.
