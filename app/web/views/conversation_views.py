from flask import Blueprint, g, request, Response, jsonify, stream_with_context
from app.web.hooks import login_required, load_model
from app.web.db.models import Pdf, Conversation
from app.chat import build_chat, ChatArgs
from app.chat.memories import memory
from langchain_core.messages import HumanMessage, AIMessage

bp = Blueprint("conversation", __name__, url_prefix="/api/conversations")


@bp.route("/", methods=["GET"])
@login_required
@load_model(Pdf, lambda r: r.args.get("pdf_id"))
def list_conversations(pdf):
    c_dict = [c.as_dict() for c in pdf.conversations]
    for c in c_dict:
        config = {"configurable": {"thread_id": c["id"]}}
        checkpoint_tuple = memory.get_tuple(config)
        # print(checkpoint_tuple)
        if checkpoint_tuple:
            for message in checkpoint_tuple[1]["channel_values"]["messages"]:
                if message.content:
                    # print(message.content)
                    if isinstance(message, HumanMessage):
                        c["messages"].append({"role": "human", "content": message.content})
                    elif isinstance(message, AIMessage):
                        c["messages"].append({"role": "ai", "content": message.content})
    return c_dict


@bp.route("/", methods=["POST"])
@login_required
@load_model(Pdf, lambda r: r.args.get("pdf_id"))
def create_conversation(pdf):
    conversation = Conversation.create(user_id=g.user.id, pdf_id=pdf.id)

    return conversation.as_dict()


@bp.route("/<string:conversation_id>/messages", methods=["POST"])
@login_required
@load_model(Conversation)
def create_message(conversation):
    input = request.json.get("input")
    streaming = request.args.get("stream", False)

    pdf = conversation.pdf

    chat_args = ChatArgs(
        conversation_id=conversation.id,
        pdf_id=pdf.id,
        streaming=streaming,
        metadata={
            "conversation_id": conversation.id,
            "user_id": g.user.id,
            "pdf_id": pdf.id,
        },
    )

    return Response(
        stream_with_context(build_chat(chat_args, input)), mimetype="text/event-stream"
    )

    graph = build_chat(chat_args, input)

    if not graph:
        return "Chat not yet implemented!"

    

    


    # if streaming:
    #     return Response(
    #         stream_with_context(chat.stream(input)), mimetype="text/event-stream"
    #     )
    # else:
    #     return jsonify({"role": "assistant", "content": chat.run(input)})
