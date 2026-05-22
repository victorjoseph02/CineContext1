
### Setup
pip install langchain langchain-aws langchain-tavily langgraph python-dotenv streamlit


YouTube Clip Reference: youtube.com/watch?v=jane6C4rIwc


### Current Phase  — Web Search + Structured Logging (app.py & web.py) 

run >> python main.py (only BACKEND)

run >> python -m streamlit run app.py (frontend & backend in localhost)

- In this phase, I implemented structured response logging via response_logger.py — all responses are automatically appended to responses.json.

- I also added a web search tool using the Tavily API (free tier: 1,000 searches/month).

- The tool is called only when the information isn't available in knowledge.json, and only for movie-related queries — spoiler rules still apply.

- Also implemented enriched_query which passes constraints to what inforomation should be fetched from web according to the scene

Queries to Try:

>> 04:30 -- who composed this movie?
   Hans Zimmer (from knowledge.json)

>> what else did he compose?
   [fetched from web] Inception, Interstellar, Gladiator...

>> where can i get batman gloves?
   [fetched from web] relevant shopping/reference results





   