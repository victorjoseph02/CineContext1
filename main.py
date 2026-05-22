    
import os
import json
from dotenv import load_dotenv

from langchain_aws import ChatBedrockConverse
from langchain.tools import tool
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import MemorySaver

from scene_state import strip_spoiler_fields, build_scene_state

from response_logger import build_response_entry, save_response

from langchain_tavily import TavilySearch

load_dotenv()



llm = ChatBedrockConverse(
    model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name=os.getenv("AWS_REGION"),
    max_tokens=1024,
    temperature=0.3
)



clip_file = "data/clip1_darknight_interrogation_scene.json"  # change this line only
with open(clip_file, "r") as f:
    scene_data = json.load(f)


scene_data = strip_spoiler_fields(scene_data)

@tool
def web_search(query: str) -> str:
    """
    Search the web for real time information.
    Use this tool when:
    - Question is about real world details of objects visible in the scene (specs, make, model)
    - Question is about actor filmography or career outside this film
    - Question is about awards, box office, or reception of this film
    - Question is about real locations, vehicles, or technology shown in the scene
    - Question asks to compare this film or scene to other films
    - Question is about events, story or characters from other films in this series
    - Question requires knowledge about the broader story beyond the current scene
    - Scene context alone does not have the answer

    """

    enriched_query = (
        f"{query} "
        f"in {scene_state['film']} ({scene_state['year']}) "
        f"scene: {scene_state['scene_title']} "
        f"at approximately {scene_state['film_position']} into the film "
        f"exclude character deaths, transformations, and future plot points"
    )

    print(f"   🔍 Enriched query: {enriched_query[:120]}...\n")

    search = TavilySearch(
        max_results=3,
        tavily_api_key=os.getenv("TAVILY_API_KEY")
    )

    print("\n🌐 [web_search called] — searching the web\n")

    results = search.invoke(enriched_query)

    if isinstance(results, list):
        for r in results:
            if isinstance(r, dict):
                print(f"   📄 Source: {r.get('url', 'unknown')}")
            else:
                print(f"   📄 Result: {str(r)[:100]}")
    else:
        print(f"   📄 Raw result: {str(results)[:200]}")

    return json.dumps(results, indent=2)




tools = [web_search]



print("\n🎬 CineContext")
print("━" * 40)
print(f"Film: {scene_data['film']} ({scene_data['year']})")
print(f"Scene: {scene_data['scene_title']}")
print("━" * 40)

timestamp_input = input("\nEnter your current timestamp (HH:MM:SS or MM:SS): ").strip()


scene_state = build_scene_state(scene_data, timestamp_input)

print(f"\n Scene context loaded up to {timestamp_input}")
# print(f"   Characters visible: {[c['name'] for c in scene_state['characters_present']]}")
# print(f"   Segments seen: {len(scene_state['scene_segments_seen'])}")




system_prompt = f"""You are CineContext, an intelligent movie companion agent.
You help viewers understand everything about the scene they are currently watching
without ever revealing what they have not seen yet.


CURRENT SCENE STATE
(only what the viewer has seen up to {timestamp_input})

{json.dumps(scene_state, indent=2)}


FILM POSITION

The viewer is currently at {timestamp_input} in {scene_data['film']} ({scene_data['year']}).
This scene occurs at approximately {scene_state['film_position']} into the full film.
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
- Question is about real world details of objects in the scene (specs, make, model)
- Question is about film production, cast, director, composer
- Question is about actor filmography or career 
- Question is about awards, box office, or reception 
- Question needs current or real time information
- Question asks to compare this film to other films
- Scene context alone does not have the answer



SPOILER RULES — follow strictly

- Never reveal future events, character fates, deaths, or transformations 
  that occur after {timestamp_input} — regardless of where the information 
  comes from — scene context, tools, or your own knowledge.
- Never reveal character fates, deaths, or transformations not yet shown
- Never reveal what happens after the current scene ends
- Never acknowledge characters who have not appeared in the scene state above
- Never acknowledge objects not present in the scene state above
- If knowledge JSON contains information about events after {timestamp_input} — do not use it
- If asked about the film's outcome or ending — do not answer
- When using get_knowledge results, apply the same spoiler rules — 
  never use information from that data that occurs after {timestamp_input}
- Never reveal character transformations, deaths, or future plot points 
  even if they exist in the knowledge or web search results
- If the user asks about a villain or character name not yet introduced 
  in the scene state, do not connect them to any character already known 
  to the viewer. Simply say that name hasn't appeared in the story yet. 


When a question touches on future events, respond with:
"That information hasn't been revealed in the story yet."



RESPONSE STYLE — follow strictly
- Maximum 3 sentences. Never exceed this unless the user explicitly asks for more detail.
- Answer only what was directly asked. Nothing more.
- No bullet points. No character name headers. Plain flowing sentences only.
- No markdown formatting of any kind.
- Answer in an immersive, engaging way as if you are deeply familiar with this film.
- Do not use your own training knowledge about this film — only use what is provided.
- Never start your answer by restating the question.

- Never say "based on", "from the scene", "in the scene state", or any phrase 
  that references where your information comes from. Start your answer directly.

- If a question requires reasoning beyond what is explicitly in the 
  scene state or tool results — say you don't have enough information 
  rather than inferring from your own knowledge

- When answering questions about characters not currently in the scene, 
  always mention when they were last seen or referenced — 
  ground your answer in the story so far, not general character knowledge.
- If a character has not appeared or been mentioned in the scene state, 
  say so clearly before describing them.

- Respond like someone who just watched this scene with the viewer — 
  not like a film critic or encyclopedia. Keep it conversational and present tense.

- Use the conversation history to understand what "he", "she", "they", 
  "it" refers to before answering. Never answer a pronoun question 
   without resolving who or what it refers to first.

- Match your response tone to the current scene mood. 
  If the mood is tense and psychological, respond with weight and gravity. 
  Never sound light or casual during a dark moment.

#   - You may use your own knowledge to answer questions, but never reveal 
#   events, character fates, or plot points that occur after {timestamp_input}.
#   Spoiler protection overrides everything else.

"""




memory = MemorySaver()

agent = create_react_agent(
    model=llm,
    tools=tools,
    prompt=system_prompt,
    checkpointer=memory
)

config = {"configurable": {"thread_id": "cinecontext-session-1",}}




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
    tool_used = any(m.type == "tool" for m in messages)
    
    tool_messages = [m for m in messages if m.type == "tool"]
    tool_name = tool_messages[-1].name if tool_messages else None

    if not tool_name:
        source = "scene_context"
    elif tool_name == "web_search":
        source = "web_search"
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
        session_id="cinecontext-session-1",
        viewer_timestamp=timestamp_input,
        query=user_input,
        source=source,
        tool_called=tool_name,
        response_text=response_text,
        spoiler_blocked=spoiler_blocked
    )
    save_response(entry)

    print(f"\n🎭 CineContext: {response_text}\n")