# Boardcast

Python CLI that recommends a snowboard from rider fit, resort, and weather.

## Principles

- Keep the code small and readable. Prefer the standard library.
- One logical change per commit.
- Use conventional commits: `<type>: <description>`.
- Allowed types include `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `style`, `perf`, `build`, and `ci`.

## Commands

```bash
python3 -m boardcast
python3 -m boardcast --help
python3 -m unittest discover -s tests -v
```

## Layout

- `boardcast/cli.py` — prompts, flags, and output
- `boardcast/recommend.py` — rider fit and scoring
- `boardcast/boards.json` — starter catalog
- `boardcast/apis.py` — resort, weather, and snow lookup
- `boardcast/conditions.py` — weather to riding condition

## Data

Credit SkiForecast, Open-Meteo, PowderCow, and OpenStreetMap when reusing their data. Open-Meteo's free API is for non-commercial use.

Catalog specs should follow manufacturer size charts. Weight and waist width matter more than brand names.
