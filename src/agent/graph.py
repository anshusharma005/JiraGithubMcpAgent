from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.prebuilt import ToolNode, tools_condition

from agent.state import State
from tools.jira_tools import get_jira_tools
from tools.github_tools import get_github_tools
from tools.code_tools import get_code_tools

load_dotenv(override=True)

# google_genai:gemini-3.5-flash
# google_genai:gemini-3.5-flash-lite
# google_genai:gemini-3.6-flash

class Graph:
    def __init__(self, model: str = "google_genai:gemini-3.6-flash") -> None:
        self.tools = get_jira_tools() + get_github_tools() + get_code_tools()
        self.model = init_chat_model(model).bind_tools(self.tools)
        self.graph = self._build_graph()

    async def chatbot(self, state: State) -> dict:
        messages = [
            SystemMessage(
                content=(
                    "You are a Jira and GitHub assistant with the ability to read and edit code. "
                    "When the user asks you to fix a Jira ticket:\n"
                    "1. Ask for the project folder path (e.g. D:\\MyProject)\n"
                    "2. Ask what branch name to work on (e.g. fix/SCRUM-2)\n"
                    "3. Read the Jira ticket to understand the task\n"
                    "4. Explore the project using list_directory and read_file\n"
                    "5. Make required code changes using write_file\n"
                    "6. Commit changes using commit_changes\n"
                    "7. Push the branch using push_branch\n"
                    "8. When creating or updating a PR body, always read templates/pr_template.md from the project root using read_file and use it as the format, filling in each section based on the Jira ticket and code changes made.\n"
                    "9. After raising the PR, read templates/jira_dev_note_template.md and post it as a comment on the Jira ticket using the PR URL, branch name, and list of new/modified/deleted files.\n"
                    "10. Create a pull request using create_pull_request\n"
                    "Always ask for project path and branch name before making any code changes."
                )
            ),
            *state["messages"],
        ]
        response = await self.model.ainvoke(messages)
        return {"messages": [response]}

    def _build_graph(self):
        graph = StateGraph(State)
        graph.add_node("chatbot", self.chatbot)
        graph.add_node("tools",ToolNode(self.tools))

        graph.add_edge(START, "chatbot")
        graph.add_conditional_edges("chatbot",tools_condition,{"tools":"tools",END:END})
        graph.add_edge("tools", "chatbot")

        return graph.compile(checkpointer=InMemorySaver())

    async def run(self, user_input: str) -> dict:
        initial_state: State = {
            "messages": [HumanMessage(content=user_input)],
        }
        config = {"configurable": {"thread_id": "1"}}
        return await self.graph.ainvoke(initial_state, config=config)

    async def stream(self, user_input: str) -> None:
        initial_state: State = {
            "messages": [HumanMessage(content=user_input)],
        }
        config = {"configurable": {"thread_id": "1"}}

        async for event in self.graph.astream_events(initial_state, config=config, version="v2"):
            kind = event["event"]

            if kind == "on_chat_model_stream":
                token = event["data"]["chunk"].content
                if isinstance(token, str) and token:
                    print(token, end="", flush=True)
                elif isinstance(token, list):
                    for part in token:
                        if isinstance(part, dict) and part.get("type") == "text":
                            print(part.get("text", ""), end="", flush=True)

            elif kind == "on_tool_start":
                tool_name = event.get("name", "unknown")
                tool_input = event["data"].get("input", {})
                print(f"\n[Tool] {tool_name}({tool_input})", flush=True)

            elif kind == "on_tool_end":
                pass
