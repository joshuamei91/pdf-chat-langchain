import random
from langchain_openai import ChatOpenAI
from app.chat.models import ChatArgs
from app.chat.vector_stores import retriever_map
from app.chat.llms import llm_map
from app.chat.chains.retrieval import StreamingConversationalRetrievalChain
from app.web.api import (
    set_conversation_components,
    get_conversation_components
)
from app.chat.score import random_component_by_score
from app.web.config import Config

from functools import partial
from typing import Literal
from langgraph.graph import MessagesState, StateGraph, END
from langchain_core.tools import tool
from langchain_core.messages import SystemMessage
from langgraph.prebuilt import ToolNode, tools_condition
from langchain_core.runnables.config import RunnableConfig
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool
import boto3

def select_component(
    component_type, component_map, chat_args
):
    components = get_conversation_components(
        chat_args.conversation_id
    )
    previous_component = components[component_type]

    if previous_component:
        builder = component_map[previous_component]
        return previous_component, builder(chat_args)
    else:
        random_name = random_component_by_score(component_type, component_map)
        builder = component_map[random_name]
        return random_name, builder(chat_args)


def build_chat(chat_args: ChatArgs, input: str):
    retriever_name, retriever = select_component(
        "retriever",
        retriever_map,
        chat_args
    )
    llm_name, llm = select_component(
        "llm",
        llm_map,
        chat_args
    )
    set_conversation_components(
        chat_args.conversation_id,
        llm=llm_name,
        retriever=retriever_name,
        memory="postgres_saver"
    )

    connection_kwargs = {
        "autocommit": True,
        "prepare_threshold": 0,
    }

    if Config.DEPLOYMENT_ENVIRONMENT == "dev":
        session = boto3.Session()
        client = session.client('rds')
        token = client.generate_db_auth_token(DBHostname=Config.DB_ENDPOINT, Port=Config.DB_PORT, DBUsername=Config.DB_USER, Region=Config.REGION)
        Config.SQLALCHEMY_DATABASE_URI = f"postgresql://{Config.DB_USER}:{token}@{Config.DB_ENDPOINT}:{Config.DB_PORT}/{Config.DB_NAME}"

    with ConnectionPool(
        # Example configuration
        conninfo=Config.SQLALCHEMY_DATABASE_URI,
        max_size=20,
        kwargs=connection_kwargs,
    ) as pool:
        checkpointer = PostgresSaver(pool)

        # NOTE: you need to call .setup() the first time you're using your checkpointer
        checkpointer.setup()
        
        graph_builder = StateGraph(MessagesState)
        graph_builder.add_node("query_or_respond", partial(query_or_respond, llm=llm))
        graph_builder.add_node(tools)
        graph_builder.add_node("generate", partial(generate, llm=llm))

        graph_builder.set_entry_point("query_or_respond")
        graph_builder.add_conditional_edges(
            "query_or_respond",
            tools_condition,
        )
        graph_builder.add_edge("tools", "generate")
        graph_builder.add_edge("generate", END)

        graph = graph_builder.compile(checkpointer=checkpointer)

        for msg, metadata in graph.stream(
            {"messages": [{"role": "user", "content": input}]},
            {"configurable": {"retriever": retriever, "thread_id": chat_args.conversation_id}},
            stream_mode="messages",
        ):
            # print(msg.content + "," + metadata["langgraph_node"])
            if (
                msg.content
                and not isinstance(msg, HumanMessage)
                and metadata["langgraph_node"] in ["generate", "query_or_respond"]
            ):
                # print(msg.content, end="|", flush=True)
                yield msg.content
   
@tool(response_format="content_and_artifact", parse_docstring=True)
def retrieve(query: str, config: RunnableConfig):
    """Retrieve information related to a query.
    
    Args:
        query: Query to pass to the retriever to get relevant information
    """
    retriever = config.get("configurable", {}).get("retriever")
    retrieved_docs = retriever.invoke(query)
    serialized = "\n\n".join(
        (f"Source: {doc.metadata}\n" f"Content: {doc.page_content}")
        for doc in retrieved_docs
    )
    return serialized, retrieved_docs

# Step 1: Generate an AIMessage that may include a tool-call to be sent.
def query_or_respond(state: MessagesState, llm: ChatOpenAI):
    """Generate tool call for retrieval or respond."""
    llm_with_tools = llm.bind_tools([retrieve])
    response = llm_with_tools.invoke(state["messages"])
    # MessagesState appends messages to state instead of overwriting
    return {"messages": [response]}


# Step 2: Execute the retrieval.
tools = ToolNode([retrieve])


# Step 3: Generate a response using the retrieved content.
def generate(state: MessagesState, llm: ChatOpenAI):
    """Generate answer."""
    # Get generated ToolMessages
    recent_tool_messages = []
    for message in reversed(state["messages"]):
        if message.type == "tool":
            recent_tool_messages.append(message)
        else:
            break
    tool_messages = recent_tool_messages[::-1]

    # Format into prompt
    docs_content = "\n\n".join(doc.content for doc in tool_messages)
    system_message_content = (
        "You are an assistant for question-answering tasks. "
        "Use the following pieces of retrieved context to answer "
        "the question. If you don't know the answer, say that you "
        "don't know. Use three sentences maximum and keep the "
        "answer concise."
        "\n\n"
        f"{docs_content}"
    )
    conversation_messages = [
        message
        for message in state["messages"]
        if message.type in ("human", "system")
        or (message.type == "ai" and not message.tool_calls)
    ]
    prompt = [SystemMessage(system_message_content)] + conversation_messages

    # Run
    response = llm.invoke(prompt)
    return {"messages": [response]}
