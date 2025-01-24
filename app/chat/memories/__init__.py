from .sql_memory import build_memory
from .window_memory import window_buffer_memory_builder
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
import sqlite3

# memory_map = {
#     "sql_buffer_memory": build_memory,
#     "sql_window_memory": window_buffer_memory_builder
# }

conn = sqlite3.connect("sqlite.db", check_same_thread=False) # TODO
memory = SqliteSaver(conn)
# memory = MemorySaver()

def memory_saver_builder(chat_args):
    return memory

memory_map = {
    "memory_saver": memory_saver_builder
}