<div align="center">

<img src="assets/readme/banner.svg" alt="TECHLE. Your daily tech digest: tech news, AI agents, comparisons, reviews and a PC builder." width="100%">

<br><br>

<a href="https://techle-hub.onrender.com"><img src="assets/readme/btn-try.svg" alt="Try TECHLE live. Opens the app, nothing to install." height="72"></a>

<sub>The demo sleeps when nobody uses it, so the first visit can take about a minute.</sub>

</div>

<br>

**TECHLE** is one place for everything new in electronics: phones, laptops, headphones, earbuds, speakers, keyboards, mice, printers and PC parts. It collects the news, compares what stores in Egypt charge, and has a team of nine AI agents that answers questions such as *"Best laptop under 40,000 EGP for university"*.

Every answer names its sources. Prices are in Egyptian pounds and come from the stores' own pages.

<div align="center">
<img src="assets/readme/features.svg" alt="Tech news from 15 sites, nine AI agents, prices from six stores in Egypt, a PC builder, comparisons, and no invented numbers." width="100%">
</div>

## What you can do

| Page | What it is for |
|---|---|
| 📰 **News** | The latest stories with their pictures, by product and by kind: launches, rumors and leaks, reviews, deals. **Trending Now** shows what several sites write about at once |
| ✨ **Ask the Agents** | Ask what to buy, whether a price is fair, or what is new this week |
| 🏷️ **Prices** | Search and sort the products of six stores |
| 🖥️ **PC Builder** | A PC for your budget, from parts that are on sale now and fit each other |
| ⭐ **Reviews** | Reviews and buying guides only |
| ⚖️ **Comparisons** | Up to four products side by side |

The buttons at the top search everything, show what is new since your last visit, and open the stories you saved.

## How the agents work

<div align="center">
<img src="assets/readme/agents.svg" alt="Your question goes to the supervisor, which picks up to four of seven specialists. The advisor weighs their findings and gives one answer with sources." width="100%">
</div>

| Agent | What it does |
|---|---|
| 🧭 **Supervisor** | Reads the product, the budget and the use from your question, and picks the specialists |
| 📰 **News** | Says what is new |
| ⏳ **Timing** | Looks for launches, leaks and price rises, to tell if now is a good moment to buy |
| ⭐ **Reviews** | Reports what testers wrote |
| 🏷️ **Prices** | Compares the stores, and checks a price you found |
| 🔬 **Specs** | Compares products, and checks the features you asked for |
| 💸 **Deals** | Finds discounts |
| 🖥️ **PC builder** | Explains the builds that fit the budget |
| 🧠 **Advisor** | Weighs the findings and gives one answer |

**The agents never write a price or a spec themselves.** Those sentences are prepared from the collected data, and the agents choose which of them matter. What they do write, such as the summary of a story, is checked before it is saved: the source must exist, the numbers must be in it, and a rumor may not become a fact. If an agent fails, fixed rules do its part.

## Questions to try

| Question | What you get |
|---|---|
| Best laptop under 40,000 EGP for university | A pick, its price, the reasons and the alternatives |
| Should I buy the Galaxy S26 or iPhone 17? | The price difference and the specs that matter |
| Build me a gaming PC for 60,000 | A list of parts that fit, with the total |
| I found an RTX 5060 for 25,000, is that fair? | The same product in the stores, and a clear yes or no |
| What is new in phones this week? | A short summary with links |

## Good to know

- Specs are read from the product names the stores write. Check the store page before you buy.
- "% off" compares with the store's own regular price, not with other stores.
- The power a PC draws is an estimate. The builder does not know the length of a graphics card or the height of a cooler.
- Graphics card performance and US launch prices are a snapshot from December 2026.
- The agents answer a limited number of questions a day. After that, fixed rules answer.
- There are no accounts. Saved stories stay in your own browser.

<details>
<summary><b>Where the prices and news come from</b></summary>

<br>

**Stores:** 2B, UpToDate, Solid Hardware, El Nour Tech, Baraka Computer and Sigma Computer. Many stores ask less for a part when you buy a whole PC from them. That price is never saved. Sold out and used products and bundles are left out.

**Stores that are not included:**

| Store | Reason |
|---|---|
| B.TECH, Raya, Ennap, CompuScience, AHW Store, Kimo Store | Their terms do not allow automated reading |
| Dream2000, Tradeline | Their product pages refuse the collector |
| Compumarts, Amazon.eg, Noon | Their sites refused the collector or did not answer |

**News:** titles, short excerpts, pictures and links from the feeds of 15 sites. No articles are copied, and the pictures load from the sites' own addresses.

**Other sources:** [Rates By Exchange Rate API](https://www.exchangerate-api.com) for the dollar rate, [Tom's Hardware](https://www.tomshardware.com/reviews/gpu-hierarchy,4388.html) and [Blender Open Data](https://opendata.blender.org/) for graphics card performance.

The news is collected every six hours and the prices once a day. The collector follows each site's `robots.txt` and pauses between pages.

</details>

<details>
<summary><b>Run it on your own computer</b></summary>

<br>

```bash
docker compose up --build
```

Then open <http://localhost:8501>. Without a key the app runs in demo mode: real news and prices, answers by fixed rules. To switch the agents on, set `GROQ_API_KEY` first. `.streamlit/secrets.toml.example` says where to get a free one.

To change the code, run it without the container:

```bash
pip install -r requirements-dev.txt
streamlit run app.py
python -m pytest
```

To collect fresh data, run `python -m scraper.news`, `python -m scraper.rates` or `python -m scraper.stores`. For another country, change `data/market.json` and `data/stores.json`.

</details>

<details>
<summary><b>Project structure</b></summary>

<br>

```
.
├── app.py             # header, menu and pages
├── views/             # one file for each page
├── ui.py              # the pieces the pages are made of
├── assets/ static/    # the design and the artwork
├── advisor/           # the nine agents, their tools and rules, and the PC builder
├── scraper/           # collects news, prices and the dollar rate
├── data/              # what was collected
├── tests/
├── Dockerfile         # the app as a container
├── compose.yaml       # runs the container on your computer
└── render.yaml        # runs the container online
```

</details>

## Credits

Built by **Ahmed Elmasry** ([@Ahmed-ssam](https://github.com/Ahmed-ssam)).
