<div align="center">

<img src="assets/readme/banner.svg" alt="TECHLE. Your daily tech digest: tech news, AI agents, comparisons, reviews and a PC builder." width="100%">

<br><br>

<a href="https://techle.streamlit.app"><img src="assets/readme/tickle.svg" alt="Let’s Start Techling 😂🪶 Krr krr krr" width="520"></a>

<br><br>

<a href="https://techle.streamlit.app"><img src="assets/readme/btn-try.svg" alt="Try TECHLE live. Opens the app, nothing to install." height="72"></a>

<sub>The demo sleeps when nobody uses it for a while. If it is asleep, click the button on the page and wait about a minute.</sub>

</div>

<br>

**TECHLE** is one place for everything new in electronics: phones, laptops, headphones, earbuds, speakers, keyboards, mice, printers and PC parts. It collects the news, compares what stores in Egypt charge, and has a team of nine AI agents that answers questions such as *"Best laptop under 40,000 EGP for university"*.

Ask in English or in Arabic, and the answer comes in the same language. Every answer names its sources. Prices are in Egyptian pounds and come from the stores' own pages.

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

## How TECHLE works

Two things happen separately. A collector fills the app with news and prices on a schedule. The agents work only when somebody asks a question, and they answer from what was collected.

### 1. Collecting the data

<div align="center">
<img src="assets/readme/data.svg" alt="News sites, stores and the dollar rate are read by the collector. Fixed rules filter what it finds. The result is saved in the repository, and the live app reads it." width="100%">
</div>

A scheduled job on GitHub ([`collect.yml`](.github/workflows/collect.yml)) starts the collector. No language model takes part in this, only fixed rules.

- **News, every three hours.** It reads the feeds of 15 sites and keeps the headline, a short excerpt, the link and the address of the picture. Foreign sales, gift lists and business news are left out. Each story is sorted by product and by kind: launch, leak, review, guide or news. The same headline is saved only once.
- **Prices, once a day.** Each of the six stores has its own reader. Used and sold out products are left out, and so are prices that cannot be right. Each product is saved with its store, price, link and date.
- **The dollar rate, once a day.** It is used to compare graphics cards with their US launch price.

The job saves the result in [`data/`](data), and the live app reads the new files. News, Prices, PC Builder, Reviews and Comparisons show this data directly, without a language model.

### 2. From a question to an answer

<div align="center">
<img src="assets/readme/agents.svg" alt="Your question goes to the supervisor, which picks up to four of seven specialists. The advisor weighs their findings and gives one answer with sources." width="100%">
</div>

1. **The supervisor makes a plan.** It takes the product, the budget, the use and the features you want from the question and from your last three questions, and picks up to four specialists. Fixed rules read the question too: if you wrote 40,000, or "٤٠ ألف" in Arabic, the plan says 40,000. A question that is not about electronics ends here.
2. **The app prepares the facts.** Before a specialist is asked, the app looks up what it needs: the newest stories for one agent, finished sentences with prices or specs for another.
3. **The specialists work at the same time.** Each one saves up to four findings that matter for your question.
4. **The advisor decides.** It gets all the findings and a list of products, the best fitting ones first. Its answer is one of five: buy, wait, the price you found is too high, a PC build, or information. It writes one headline and chooses the sentences that support it.
5. **The page shows the answer** with its sources, the alternatives, and what each agent found. If somebody asks the same question again that day and the data has not changed, the saved answer is shown.

**The language.** An answer is in the language of its question. The rules read an Arabic question by putting its words into English first ([`arabic.py`](advisor/arabic.py)), so both languages share the same rules. The sentences with prices and specs exist in both languages ([`wording.py`](advisor/wording.py)), and the agents are told which one to write in. Names of products and stores, and headlines of stories, stay as they are.

**An example.** *"Best laptop under 40,000 EGP for university"* becomes: laptop, 40,000, study. The supervisor sends it to Prices, Specs and Reviews, and the advisor picks one laptop within the budget and names the store that sells it.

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

### 3. Checking every answer

**The agents never write a price or a spec themselves.** Those sentences are prepared from the collected data, and the agents choose which of them matter. What they do write is checked before it is saved:

- The source must be one that the agent was given.
- Each number in a sentence about a story must be in that story.
- A rumor may not be called confirmed.
- The headline may not contain a price or a percentage, only the budget you wrote.
- "Buy" is refused for a product above your budget.
- The answer must be in the language of the question.

When a check fails, the agent is told what is wrong and corrects it. If an agent still does not finish, fixed rules do its part and the page says so.

## Why LangGraph, LangChain, Groq and Docker

<div align="center">
<img src="assets/readme/stack.svg" alt="Docker holds the whole app. Inside it, the pages send a question to LangGraph, which decides which agents work and in which order. LangChain builds each agent. The agents ask language models that run on the servers of Groq." width="100%">
</div>

| Tool | Its job in TECHLE | Where |
|---|---|---|
| **LangGraph** | Connects the nine agents and runs them in the right order | [`advisor/graph.py`](advisor/graph.py) |
| **LangChain** | Builds each agent: its model, its instructions and its tools | [`advisor/graph.py`](advisor/graph.py), [`advisor/tools.py`](advisor/tools.py), [`advisor/models.py`](advisor/models.py) |
| **Groq** | Runs the language models that the agents think with | [`advisor/models.py`](advisor/models.py) |
| **Docker** | Packs the whole app so that it runs the same on every computer | [`Dockerfile`](Dockerfile), [`compose.yaml`](compose.yaml), [`tests.yml`](.github/workflows/tests.yml) |

### LangGraph: the order of the work

**How we use it.** Each agent is a node in a graph. The supervisor runs first, and its plan decides which specialists come next. They run at the same time, and the advisor starts when all of them are done. A question that is not about electronics ends right after the supervisor.

**Why we chose it.**

- **The path is different for each question.** "What is new in phones?" needs one specialist, "Which laptop should I buy?" needs three. The graph follows the plan instead of a fixed list of steps.
- **Less waiting.** The specialists do not wait for each other, and we did not have to write the code that starts them together and collects their results.
- **You can see the progress.** The graph reports each agent as it finishes, and the page shows it.

### LangChain: the agents themselves

**How we use it.** `create_agent` puts together a model, the agent's instructions and its tools. The tools are ordinary Python functions, for example `search_products`, `search_articles` and `submit_advice`. Each `submit` tool checks what the agent hands in. When something is wrong, it answers with an error, and the agent corrects it.

**Why we chose it.**

- **It runs the conversation between the model and its tools:** ask the model, run the tool it picked, give it the result, and repeat until the work is done.
- **We can step in between.** A small piece of middleware moves an agent to another model when the first one reaches its limit, and stops the agent as soon as its result is saved.
- **Models can be swapped.** All models look the same to our code. That is why the demo mode and the tests run the real agents and checks with a scripted model, without a key and without cost.

### Groq: the language models

**How we use it.** Groq is a service that runs language models on its own servers. All nine agents use it through LangChain, with one key. The supervisor and the advisor have the hardest jobs, so they use the largest model, `gpt-oss-120b`. The specialists take turns on two smaller ones, `gpt-oss-20b` and `qwen3.8-27b`. The models read, choose and write short sentences. The prices, the specs and the stories come from the collected data, never from a model's memory.

**Why we chose it.**

- **It costs nothing.** A free key is enough for the whole project.
- **It is fast.** The supervisor, the specialists and the advisor follow one another, so a slow model would be felt three times. Groq states about [500 tokens a second](https://console.groq.com/docs/model/openai/gpt-oss-120b) for the largest model we use.
- **Its models can use tools.** The agents work only through tools, so a model that can just chat would not do.
- **Several models with one key.** Each model has its own limit. When one reaches it, the agent continues with another.
- **We are not tied to it.** The models are named in the settings (`MAIN_MODEL` and `WORKER_MODELS`), and without a key the app still runs in demo mode.

**Its limit.** Our free key allows 100 requests a day for each model. The agents therefore answer up to 30 new questions a day for all visitors together, and 15 in one visit. After that, fixed rules answer, and the page says so.

### Docker: the same app on every computer

**How we use it.** The `Dockerfile` describes one container with Python, the packages, the pages, the artwork and the collected data. `compose.yaml` starts it on your computer with one command. On GitHub, each change is built into the container and all the tests run inside it.

**Why we chose it.**

- **No differences between computers.** What passed the tests is what runs on yours, with the same interface.
- **Nothing to set up by hand.** You do not install Python or any package yourself.
- **Free choice of host.** Any service that runs containers can run TECHLE. The live demo does not need it: it runs straight from this repository on free hosting, so it costs nothing.
- **The key stays outside.** It is given to the container when it starts and is never stored in it.

## Questions to try

| Question | What you get |
|---|---|
| Best laptop under 40,000 EGP for university | A pick, its price, the reasons and the alternatives |
| Should I buy the Galaxy S26 or iPhone 17? | The price difference and the specs that matter |
| Build me a gaming PC for 60,000 | A list of parts that fit, with the total |
| I found an RTX 5060 for 25,000, is that fair? | The same product in the stores, and a clear yes or no |
| What is new in phones this week? | A short summary with links |
| عايز سماعة لاسلكية بأقل من 6000 جنيه | An answer in Arabic, laid out from right to left |

## Good to know

- Specs are read from the product names the stores write. Check the store page before you buy.
- "% off" compares with the store's own regular price, not with other stores.
- The power a PC draws is an estimate. The builder does not know the length of a graphics card or the height of a cooler.
- Graphics card performance and US launch prices are a snapshot from December 2026.
- Questions and answers can be in Arabic. The rest of the app is in English.
- There are no accounts. Saved stories stay in your own browser.
- The robot is ticklish. Press its speech bubble on the News page to hear it giggle.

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

The news is collected every three hours and the prices once a day. The collector follows each site's `robots.txt` and pauses between pages.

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
└── compose.yaml       # runs the container on your computer
```

</details>

## Credits

Built by **Ahmed Elmasry** ([@Ahmed-ssam](https://github.com/Ahmed-ssam)).
