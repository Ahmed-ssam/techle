# TECHLE

A hub for electronics news, store prices and buying advice, run by a team of nine agents. It covers phones, laptops, headphones, earbuds, speakers, keyboards, mice, printers, PC parts and PC builds. Prices come from stores in Egypt, in Egyptian pounds.

| Page | What it does |
|---|---|
| **News** | The latest stories from 15 technology sites with their pictures, by section and kind, the discounts in the stores, and what several sites write about at once |
| **Ask the Agents** | Answers questions such as "Best laptop under 40,000 EGP for university", with a source for every statement |
| **Prices** | Search and sort the products of six stores |
| **PC Builder** | Puts a PC together from parts on sale now, and checks that they fit each other |
| **Reviews** | Reviews and buying guides only |
| **Comparisons** | Up to four products side by side: price, specs and reviews |

The buttons at the top search news and prices, show what is new since your last visit, and open your saved stories.

## How the agents work

```mermaid
flowchart LR
    Q[Question] --> S[Supervisor]
    S --> N[News]
    S --> T[Timing]
    S --> R[Reviews]
    S --> P[Prices]
    S --> C[Specs]
    S --> D[Deals]
    S --> B[PC builder]
    N & T & R & P & C & D & B --> A[Advisor]
    A --> W[Answer with sources]
```

1. The **supervisor** reads the question (product, budget, use, features) and picks up to four specialists.
2. The **specialists** work at the same time:
   - **News** says what is new.
   - **Timing** looks for launches, leaks and price rises, to tell if now is a good moment.
   - **Reviews** reports what testers wrote.
   - **Prices** compares stores, and checks a price you found.
   - **Specs** compares products and the features you asked for.
   - **Deals** finds discounts.
   - **PC builder** explains the builds that fit the budget.
3. The **advisor** weighs their findings and gives one answer: buy, wait, don't pay that, build this, or a short summary.

**Python writes every sentence that has a price, a percentage or a spec in it. The agents choose which of these sentences matter.** The models only write the headline and the summaries of articles, and both are checked before they are saved: the source must exist, the numbers must be in it, and a rumor may not become a fact. If an agent fails, fixed rules do its part.

## Files

| Place | Content |
|---|---|
| `app.py` | The start of the app: header, menu and pages |
| `views/` | One file for each page. `common.py` has what they share |
| `ui.py`, `assets/style.css`, `static/` | The HTML pieces, the design and the artwork |
| `advisor/graph.py` | The graph that connects the agents, and their instructions |
| `advisor/tools.py` | The agents' tools and the checks on what they submit |
| `advisor/facts.py` | The ready statements about prices, specs, discounts and builds |
| `advisor/fallback.py` | Answers by fixed rules, for demo mode and for an agent that fails |
| `advisor/trending.py` | Finds the subjects that several sites write about |
| `advisor/builder.py` | The PC builder and its compatibility checks |
| `advisor/search.py`, `specs.py`, `text.py`, `categories.py` | Finding products, reading specs from names, reading questions, sorting into categories |
| `scraper/` | Collects news from RSS feeds, store prices and the exchange rate |
| `data/` | Products, articles, stores and graphics card data, as JSON |
| `.github/workflows/` | Collects news and prices, and runs the tests |

## Run it on your computer

You need Python 3.12 or newer.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
streamlit run app.py
```

Without a key the app runs in demo mode: real news and prices, answers by fixed rules. To switch the agents on, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and paste your [Groq](https://console.groq.com/keys) key into it. Git ignores that file.

A free key allows 10 requests a minute and 100 a day for each model (as seen in December 2026). The supervisor and the advisor use one model, and the specialists share two others, so about 30 questions a day fit, for all visitors together. When a limit is reached, fixed rules finish the answer. The numbers are `QUESTIONS_PER_DAY` and `QUESTIONS_PER_VISIT` in `views/ask.py`.

Run the tests with `python -m pytest`.

## Deploy on Streamlit Community Cloud

1. Push the project to a GitHub repository.
2. On [share.streamlit.io](https://share.streamlit.io) choose **Create app**, then the repository and `app.py`.
3. Under **Advanced settings** choose Python 3.13 and paste `GROQ_API_KEY = "your key"` into **Secrets**.
4. On GitHub open **Actions** and enable **Collect data**. It updates the news every three hours and the prices once a day.

## Collect the data yourself

```powershell
python -m scraper.news     # about a minute
python -m scraper.rates    # the dollar rate
python -m scraper.stores   # about five minutes
```

- **The part on its own.** Many stores ask less for a part when you buy a whole PC from them. That price is never saved. When a list does not say which price it shows, the product page is read.
- **Left out:** sold out and used products, bundles, and prices that cannot be right.
- **Respect for the sites:** the collector follows `robots.txt` and pauses between two pages of one store.

Stores: 2B, UpToDate, Solid Hardware, El Nour Tech, Baraka Computer and Sigma Computer. To add one, describe it in `data/stores.json` with one of the readers in `scraper/stores.py`. Check first that its terms allow automated reading.

Not included:

| Store | Reason |
|---|---|
| B.TECH, Raya, Ennap, CompuScience, AHW Store, Kimo Store | Their terms do not allow automated reading |
| Dream2000, Tradeline | Their product pages refuse the collector |
| Compumarts, Amazon.eg, Noon | Their sites refused the collector or did not answer |

For another country, change `data/market.json` and `data/stores.json`.

## Good to know

- There are no accounts. Saved stories and the time of the last visit stay in the visitor's browser.
- Specs are read from the product names the stores write. Check the store page before you buy.
- "% off" compares with the store's own regular price, not with other stores.
- The power a PC draws is an estimate. The builder does not know the length of a graphics card or the height of a cooler.
- Graphics card performance and US launch prices are a snapshot from December 2026 and do not update by themselves.

## Sources

- Prices: the stores' own pages. Every price keeps its date.
- News: titles, short excerpts and links from the RSS feeds of the sites. No articles are copied. The pictures are the ones in the feeds, and they load from the sites' own addresses.
- Exchange rate: [Rates By Exchange Rate API](https://www.exchangerate-api.com)
- Graphics card performance: [Tom's Hardware](https://www.tomshardware.com/reviews/gpu-hierarchy,4388.html) and [Blender Open Data](https://opendata.blender.org/)
