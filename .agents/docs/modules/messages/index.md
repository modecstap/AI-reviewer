In-process `Message` hierarchy, `Broker` port, and in-memory broker. Transport only; no review pipeline types.

- [broker.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/messages/broker.py) — Port for publishing messages to handlers and fact subscribers.
- [errors.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/messages/errors.py) — Broker errors for duplicate or missing handlers.
- [in_memory.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/messages/in_memory.py) — Thread-safe in-process broker.
- [message.py](../../../../ai_reviewer/ai_reviewer/ai_reviewer/messages/message.py) — Base types for in-process pipeline messages.
