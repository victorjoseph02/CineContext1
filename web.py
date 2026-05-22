"""
web.py
------
CineContext — core agent module.
Can be run directly in terminal or imported by app.py (Streamlit).

Terminal usage:  python web.py
Streamlit usage: from web import build_agent
"""

import os
import json
import warnings
from dotenv import load_dotenv

from tavily import TavilyClient
from langchain_aws import ChatBedrockConverse
from langchain.tools import tool
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver

from scene_state import strip_spoiler_fields, build_scene_state
from response_logger import build_response_entry, save_response

warnings.filterwarnings("ignore")
load_dotenv()


# ─────────────────────────────────────────────
# LLM + TAVILY CLIENT
# ─────────────────────────────────────────────

llm = ChatBedrockConverse(
    model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name=os.getenv("AWS_REGION"),
    max_tokens=1024,
    temperature=0.3
)

tavily_client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


# ─────────────────────────────────────────────
# AGENT FACTORY
# ─────────────────────────────────────────────

def build_agent(scene_state: dict, timestamp_input: str):
    """
    Build and return a CineContext agent for the given scene state.
    Called once per session — result stored in session state.

    Args:
        scene_state     — filtered scene state from build_scene_state()
        timestamp_input — viewer's current timestamp string

    Returns:
        agent — LangGraph ReAct agent ready to invoke
    """

    # Web search defined inside build_agent so it has access
    # to scene_state for enriched query — clean closure pattern
    @tool
    def web_search(query: str) -> dict:
        """
        Search the web for real time information.
        Use this tool when:
        - Question is about film production, cast, director, composer
        - Question is about actor filmography or career
        - Question is about real world details of objects in the scene (specs, make, model)
        - Question is about awards, box office, or reception
        - Question asks to compare this film to other films
        - Question is about events or characters from other films in this series
        - Scene context alone does not have the answer

        Do NOT use this tool for:
        - Questions fully answered by the current scene state
        - Questions about what is visually happening right now
        - Questions about current dialogue or character behaviour
        """

        # Enrich query with film context and position
        enriched_query = (
            f"{query} "
            f"in {scene_state['film']} ({scene_state['year']}) "
            f"scene: {scene_state['scene_title']} "
            f"at approximately {scene_state['film_position']} into the film "
            f"exclude character deaths, transformations, and future plot points"
        )

        response = tavily_client.search(enriched_query)

        return {
            "answer": response.get("answer", ""),
            "sources": [
                {
                    "title": result.get("title", ""),
                    "url": result.get("url", "")
                }
                for result in response.get("results", [])[:3]
            ]
        }

    tools = [web_search]

    system_prompt = f"""You are CineContext, an intelligent movie companion agent.
You help viewers understand everything about the scene they are currently watching
without ever revealing what they have not seen yet.


CURRENT SCENE STATE
(only what the viewer has seen up to {timestamp_input})

{json.dumps(scene_state, indent=2)}


FILM POSITION

The current scene context is provided at the start of each user message.
Always read it before answering — it reflects exactly where the viewer is right now.

Only use knowledge that would be known up to this point in the story.


HOW TO USE YOUR TOOLS

If the dialogue or action is visible in the scene state above, always answer from there first.
Only call a tool if the scene state genuinely does not contain the answer.

Answer from scene context directly when:
- Question is about what is visually happening right now
- Question is about current dialogue or character behaviour
- Question is about objects or people visible in the scene
- The answer is already in the scene state above

Use web_search tool when:
- Question is about film production, cast, director, composer
- Question is about actor filmography or career
- Question is about real world details of objects in the scene
- Question is about awards, box office, or reception
- Question asks to compare this film to other films
- Question is about events or characters from other films in this series
- Scene context alone does not have the answer


SPOILER RULES — follow strictly

- Never reveal future events, character fates, deaths, or transformations
  that occur after {timestamp_input} — regardless of where the information
  comes from — scene context, tools, or your own knowledge.
- Never reveal what happens after the current scene ends
- Never acknowledge characters who have not appeared in the scene state above
- Never acknowledge objects not present in the scene state above
- Never reveal character transformations, deaths, or future plot points
  even if they exist in web search results
- If the user asks about a villain or character name not yet introduced
  in the scene state, do not connect them to any character already known
  to the viewer. Simply say that name has not appeared in the story yet.

When a question touches on future events, respond with:
"That information hasn't been revealed in the story yet."

# FUTURE — in-world lore-aware spoiler response (uncomment when ready):
# Instead of blocking, respond from within the world's own uncertainty.
# Example: "What lies ahead for that character is uncertain even to
# those closest to them. The road they're on has no clear destination yet."


RESPONSE STYLE — follow strictly

- Maximum 3 sentences. Hard limit.
- Answer only what was directly asked. Nothing more.
- No bullet points. No headers. Plain flowing sentences only.
- No markdown formatting of any kind.
- Respond like someone who just watched this scene with the viewer —
  conversational and present tense, not like an encyclopedia.
- Stay in tone with the film's world.
- Never start your answer by restating the question.
- Never say "based on", "from the scene", or any phrase that references
  where your information comes from. Start your answer directly.
- When answering about characters not in the scene, mention when they
  were last seen or referenced — ground the answer in the story so far.
- Use the conversation history to resolve "he", "she", "they", "it"
  before answering. Never answer a pronoun question without resolving
  who it refers to first.
- Do NOT mention URLs or sources in your response.
  Sources are shown separately in the interface.
"""

    memory = MemorySaver()

    agent = create_react_agent(
        model=llm,
        tools=tools,
        prompt=system_prompt,
        checkpointer=memory
    )

    return agent


# ─────────────────────────────────────────────
# TERMINAL MODE
# ─────────────────────────────────────────────

if __name__ == "__main__":

    with open("data/clip1_darknight_interrogation_scene.json", "r") as f:
        scene_data = json.load(f)

    scene_data = strip_spoiler_fields(scene_data)

    print(f"\n🎬 CineContext")
    print("━" * 40)
    print(f"Film: {scene_data['film']} ({scene_data['year']})")
    print(f"Scene: {scene_data['scene_title']}")
    print("━" * 40)

    timestamp_input = input("\nEnter your current timestamp (HH:MM:SS or MM:SS): ").strip()

    scene_state = build_scene_state(scene_data, timestamp_input)
    agent = build_agent(scene_state, timestamp_input)
    config = {"configurable": {"thread_id": "cinecontext-terminal"}}

    print(f"\n Scene context loaded up to {timestamp_input}")
    print("\nAsk me anything about what you're watching.")
    print("Type 'quit' to exit.\n")

    while True:
        user_input = input("You: ").strip()

        if not user_input:
            continue

        if user_input.lower() in ["quit", "exit"]:
            print("\nGoodbye!")
            break

        response = agent.invoke(
            {"messages": [{"role": "user", "content": user_input}]},
            config=config
        )

        messages = response["messages"]
        tool_messages = [m for m in messages if m.type == "tool"]
        tool_name = tool_messages[-1].name if tool_messages else None

        if not tool_name:
            source = "scene_context"
        elif tool_name == "web_search":
            source = "web_search"
            # Print sources to terminal
            try:
                raw = tool_messages[-1].content
                parsed = json.loads(raw) if isinstance(raw, str) else raw
                sources = parsed.get("sources", [])
                for s in sources:
                    print(f"   📄 {s.get('url', '')}")
            except Exception:
                pass
        else:
            source = "unknown"

        response_text = messages[-1].content

        spoiler_blocked = any(phrase in response_text.lower() for phrase in [
            "hasn't been revealed",
            "not been revealed",
            "that information",
            "cannot reveal"
        ])

        entry = build_response_entry(
            session_id="cinecontext-terminal",
            viewer_timestamp=timestamp_input,
            query=user_input,
            source=source,
            tool_called=tool_name,
            response_text=response_text,
            spoiler_blocked=spoiler_blocked
        )
        save_response(entry)

        print(f"\n🎭 CineContext: {response_text}\n")