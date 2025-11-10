from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List
import json
from .chat_handler import ChatHandler

class WebSocketManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}
        self.chat_handler = ChatHandler()

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        self.active_connections[user_id] = websocket

    def disconnect(self, user_id: str):
        self.active_connections.pop(user_id, None)

    async def handle_message(self, user_id: str, message: str, credentials):
        try:
            # Process message through chat handler
            response = await self.chat_handler.process_query(
                query=message,
                user_id=user_id,
                credentials=credentials
            )

            # Send response back through WebSocket
            if user_id in self.active_connections:
                await self.active_connections[user_id].send_json(response)
        except Exception as e:
            if user_id in self.active_connections:
                await self.active_connections[user_id].send_json({
                    "success": False,
                    "error": str(e)
                })