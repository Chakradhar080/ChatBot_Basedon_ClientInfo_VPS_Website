"""
Chat service for the VPS Management System
Integrates with MCP server for database and LLM operations
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid
import httpx
from pydantic import BaseModel
import asyncio
from functools import lru_cache
from typing import Optional

class MCPRequest(BaseModel):
    operation: str  # 'query', 'insert', 'update', 'delete', 'llm'
    source: str     # 'sqlite', 'mongodb', 'llm'
    collection: Optional[str] = None  # For MongoDB operations
    data: Optional[Dict[str, Any]] = None
    query: Optional[Dict[str, Any]] = None
    llm_prompt: Optional[str] = None

class MCPResponse(BaseModel):
    success: bool
    data: Any = None
    message: Optional[str] = None

class ChatService:
    def __init__(self, mcp_server_url: str = "http://localhost:8001"):
        self.mcp_server_url = mcp_server_url
        # Configure HTTP client with better timeouts and connection settings
        self.http_client = httpx.AsyncClient(
            timeout=httpx.Timeout(60.0, connect=10.0),  # Increased timeout to 60s to allow longer responses
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=10)  # Reduced for faster processing
        )
        # Cache for frequently asked questions and common responses
        self.response_cache = {}
        # Simple cache for client context lookups
        self.client_context_cache = {}
    
    async def make_mcp_request(self, mcp_request: MCPRequest) -> MCPResponse:
        """Make a request to the MCP server"""
        try:
            response = await self.http_client.post(
                f"{self.mcp_server_url}/mcp",
                json=mcp_request.dict(),
                timeout=60.0  # Increased timeout to allow longer responses
            )
            
            # Check if the response status is OK
            if response.status_code != 200:
                return MCPResponse(success=False, message=f"HTTP {response.status_code}: {response.text}")
                
            response_data = response.json()
            return MCPResponse(**response_data)
        except httpx.ReadTimeout:
            return MCPResponse(success=False, message="Request timeout: MCP server took too long to respond")
        except httpx.ConnectError as e:
            return MCPResponse(success=False, message=f"Connection error: Unable to reach MCP server at {self.mcp_server_url}. Error: {str(e)}")
        except httpx.HTTPStatusError as e:
            return MCPResponse(success=False, message=f"HTTP error {e.response.status_code}: {str(e)}")
        except httpx.RequestError as e:
            return MCPResponse(success=False, message=f"Request error: {str(e)}")
        except ValueError as e:  # JSON decode error
            return MCPResponse(success=False, message=f"Invalid response format from MCP server: {str(e)}. Raw response: {response.text if 'response' in locals() else 'No response'}")
        except Exception as e:
            return MCPResponse(success=False, message=f"Unexpected error: {str(e)}")
    
    async def close(self):
        """Close the HTTP client to free resources"""
        if self.http_client:
            await self.http_client.aclose()
        # Clear caches to free memory
        self.response_cache.clear()
        self.client_context_cache.clear()
    
    async def log_chat_transcript(self, client_id: str, session_id: str, messages: List[Dict[str, Any]]):
        """Log chat transcript to MongoDB via MCP server"""
        transcript_data = {
            "client_id": client_id,
            "session_id": session_id,
            "messages": messages,
            "metadata": {
                "timestamp": datetime.now().isoformat()
            }
        }
        
        mcp_request = MCPRequest(
            operation="insert",
            source="mongodb",
            collection="chat_transcripts",
            data=transcript_data
        )
        
        return await self.make_mcp_request(mcp_request)
    
    async def get_client_context(self, client_id: str) -> Dict[str, Any]:
        """Get client context from SQLite database via MCP server with caching"""
        # Check cache first
        if client_id in self.client_context_cache:
            return self.client_context_cache[client_id]
        
        mcp_request = MCPRequest(
            operation="query",
            source="sqlite",
            # For SQLite operations, use 'collection' as table name (MCP server maps this internally)
            collection="clients",
            query={"id": client_id}
        )
        
        response = await self.make_mcp_request(mcp_request)
        if response.success and response.data:
            # Cache the result for future requests
            self.client_context_cache[client_id] = response.data
            return response.data
        return None
    
    async def generate_response(self, client_id: str, message: str) -> str:
        """Generate response using Ollama via MCP server with hybrid approach"""
        # Check for basic greetings and common phrases to handle directly
        processed_message = message.lower().strip()
        
        # Define basic responses for common greetings
        if processed_message in ["hello", "hi", "hey", "greetings", "good morning", "good afternoon", "good evening"]:
            return "Hello! I'm your VPS management assistant. How can I help you with your VPS today?"
        elif processed_message.startswith("hello") or processed_message.startswith("hi ") or processed_message.startswith("hey "):
            return "Hello! I'm your VPS management assistant. How can I help you with your VPS today?"
        elif processed_message in ["how are you", "how are you doing", "how do you do"]:
            return "I'm doing well, thank you for asking! I'm here to help you with any VPS management questions or tasks."
        elif processed_message in ["what can you do", "help", "what do you do", "what are you"]:
            return "I'm your VPS management assistant! I can help you with:\n- Checking client information\n- Looking up invoices\n- Finding VPS plans\n- Answering common questions about VPS management\n\nWhat would you like to know?"
        elif processed_message in ["thank you", "thanks", "appreciate it"]:
            return "You're welcome! Is there anything else I can help you with regarding your VPS?"
        
        # Try to get cached response for repeated questions
        cache_key = f"{client_id}:{processed_message[:50]}"  # Use first 50 chars to avoid huge cache keys
        if cache_key in self.response_cache:
            return self.response_cache[cache_key]
        
        # If not a basic response, proceed with the original logic
        try:
            # Get client context to personalize response (only if it's a real client ID)
            client_context = None
            if client_id and client_id != "default_client" and len(client_id) > 10:  # Real UUIDs are longer
                client_context = await self.get_client_context(client_id)
            
            if client_context:
                # Create a personalized prompt when client context is available
                enhanced_message = f"""
                You are a helpful VPS management assistant. A client named {client_context.get('name', 'valued customer')} 
                with email {client_context.get('email', 'unknown')} is on the {client_context.get('plan', 'standard')} 
                plan. They asked: "{message}"
                
                Provide a helpful and personalized response based on their VPS plan and needs.
                """
            else:
                # Use the original message for general queries - the hybrid system will search DB as needed
                enhanced_message = f"""
                You are a helpful VPS management assistant. A user asked: "{message}"
                
                Provide a helpful response about VPS management. If the query involves looking up specific information 
                like client details, invoices, or VPS plans, the system will search the database first.
                """
            
            # For hybrid approach, use the new operation type
            mcp_request = MCPRequest(
                operation="hybrid",  # Use the new hybrid operation
                source="llm",
                llm_prompt=enhanced_message
            )
            
            response = await self.make_mcp_request(mcp_request)
            if not response.success:
                # MCP request failed completely
                error_msg = response.message if response.message else "Unknown error occurred"
                print(f"DEBUG: MCP request failed: {error_msg}")  # Add debug logging
                return f"Sorry, I'm having trouble connecting to our systems now. Error: {error_msg}"
            
            # Response was successful, now handle the data
            if response.data is None:
                print(f"DEBUG: MCP returned success but data is None")  # Add debug logging
                result = "I searched our database but couldn't find specific information related to your query."
            else:
                # Handle the different response types from hybrid approach
                if isinstance(response.data, dict):
                    source_type = response.data.get("source", "")
                    if source_type == "database":
                        # Simple DB result
                        db_data = response.data.get('data', [])
                        if db_data:
                            # Handle FAQ results specifically
                            if isinstance(db_data, list) and len(db_data) > 0 and isinstance(db_data[0], dict):
                                first_item = db_data[0]
                                # Check if it's a FAQ result
                                if first_item.get("type") == "faq":
                                    faq_data = first_item.get("data", [])
                                    if faq_data and isinstance(faq_data, list) and len(faq_data) > 0:
                                        # Return FAQ answers directly
                                        faq_answers = []
                                        for faq in faq_data[:3]:  # Limit to first 3 FAQs
                                            if isinstance(faq, dict):
                                                faq_answers.append(f"Question: {faq.get('question', 'N/A')}\nAnswer: {faq.get('answer', 'N/A')}")
                                        if faq_answers:
                                            result = "\n\n".join(faq_answers)
                                        else:
                                            result = f"I found this information in our records: {str(db_data)}"
                                    else:
                                        result = f"I found this information in our records: {str(db_data)}"
                                
                                # Check if it's a client result
                                elif first_item.get("type") == "client":
                                    client_data = first_item.get("data", {})
                                    if client_data:
                                        result = f"I found this client information in our records: {str(client_data)}"
                                    else:
                                        result = f"I found this information in our records: {str(db_data)}"
                                else:
                                    result = f"I found this information in our records: {str(db_data)}"
                            else:
                                # Generic database result
                                result = f"I found this information in our records: {str(db_data)}"
                        else:
                            result = "I searched our database but couldn't find specific information related to your query."
                    elif source_type == "hybrid":
                        # Combined DB and LLM result
                        llm_response = response.data.get("llm_response", "")
                        db_results = response.data.get("db_results", [])
                        if llm_response and str(llm_response).strip():
                            result = llm_response
                        elif db_results:
                            # Check if we have FAQ results to return directly
                            for result_item in db_results:
                                if isinstance(result_item, dict) and result_item.get("type") == "faq":
                                    faq_data = result_item.get("data", [])
                                    if faq_data and isinstance(faq_data, list) and len(faq_data) > 0:
                                        faq_answers = []
                                        for faq in faq_data[:3]:  # Limit to first 3 FAQs
                                            if isinstance(faq, dict):
                                                faq_answers.append(f"Question: {faq.get('question', 'N/A')}\nAnswer: {faq.get('answer', 'N/A')}")
                                        if faq_answers:
                                            result = "\n\n".join(faq_answers)
                                            break
                            
                            # Fallback to generic response
                            if result == llm_response:  # Check if result was not set from FAQ
                                result = f"I found this in our database: {str(db_results)}"
                        else:
                            result = "I've analyzed your query but couldn't find specific information in the database."
                    elif source_type == "hybrid_error":
                        # Hybrid processing had LLM error but has DB results
                        db_results = response.data.get("db_results", [])
                        error_msg = response.data.get("error", "Unknown error")
                        if db_results:
                            result = f"I found this in our database: {str(db_results)}. However, I couldn't process it with the AI: {error_msg}"
                        else:
                            result = f"I'm having trouble processing your request: {error_msg}"
                    elif source_type == "llm_error":
                        # Pure LLM error
                        error_msg = response.data.get("error", "Unknown error")
                        result = f"I'm having trouble processing your request: {error_msg}"
                    elif source_type == "llm":
                        # Pure LLM response
                        llm_data = response.data.get("data", {})
                        if isinstance(llm_data, dict):
                            if "response" in llm_data:
                                result = llm_data["response"]
                            elif "error" in llm_data:
                                result = f"I'm having trouble with the AI service: {llm_data['error']}"
                            else:
                                result = str(llm_data) if str(llm_data).strip() else "I couldn't generate a response for your query."
                        else:
                            result = str(llm_data) if str(llm_data).strip() else "I couldn't generate a response for your query."
                    else:
                        # Fallback for other response types
                        result = str(response.data)
                else:
                    # Direct response (not a dict)
                    result = str(response.data) if str(response.data).strip() else "I couldn't find information about that in our database."
            
            # Cache the response for future identical requests
            self.response_cache[cache_key] = result
            return result
        except Exception as e:
            # This is the ultimate fallback for any unexpected errors
            error_msg = f"An unexpected error occurred: {str(e)}"
            print(f"DEBUG: Unexpected error in generate_response: {error_msg}")  # Add debug logging
            return f"I'm having trouble processing your request due to a system issue. Please try again later."
    
    async def handle_chat_message(self, client_id: str, session_id: str, user_message: str) -> str:
        """Handle a chat message from a user"""
        # Log the incoming message
        incoming_message = {
            "role": "user",
            "text": user_message,
            "ts": datetime.now().isoformat()
        }
        
        # Generate response
        bot_response = await self.generate_response(client_id, user_message)
        
        # Log the bot response
        bot_message = {
            "role": "assistant",
            "text": bot_response,
            "ts": datetime.now().isoformat()
        }
        
        # Log the entire conversation to MongoDB
        await self.log_chat_transcript(client_id, session_id, [incoming_message, bot_message])
        
        return bot_response

# Global chat service instance
chat_service = ChatService()