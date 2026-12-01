# React Reader (initial foundation)

This frontend is being added alongside the existing Python reader. It deliberately reuses the existing Python API and JSON persistence files (`bookmarks.json`, `favorites.json`, and `reader_progress.json`). It does not create a second copy of those records.

## Development

1. From the project root, start the API in one terminal:

   ```bash
   py run_reader_api.py
   ```

2. In another terminal:

   ```bash
   cd reader_frontend
   npm install
   npm run dev
   ```

3. Open `http://127.0.0.1:5173`.

The Vite development server proxies `/api`, `/img`, `/thumb`, and `/pthumb` to the existing Python reader server on port `8765`.

## Architecture

`src/features/` contains feature modules. `src/shared/` contains reusable UI and API infrastructure. `src/app/` owns application composition and routing. The first pass includes library browsing, bookmarks, favorites, and a basic page reader; it is a foundation, not yet a feature-complete replacement for the current reader.
