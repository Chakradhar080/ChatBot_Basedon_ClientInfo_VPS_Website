"""
MCP (Model Context Protocol) Server for VPS Management System
Handles database operations (SQLite and MongoDB) and LLM integration (Ollama)
"""
import asyncio
from typing import Dict, Any, List
from fastapi import FastAPI
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import os
import sys
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

# Add parent directory to path so we can import app modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

# Import for SQLite database operations
from sqlalchemy.orm import Session
try:
    from app.database import SessionLocal
    from app import crud, models, schemas
    SQLITE_AVAILABLE = True
except ImportError as e:
    print(f"SQLite imports failed: {e}")
    SQLITE_AVAILABLE = False

# Import for MongoDB operations
try:
    from motor.motor_asyncio import AsyncIOMotorClient
    MONGO_AVAILABLE = True
except ImportError as e:
    print(f"MongoDB imports failed: {e}")
    MONGO_AVAILABLE = False

# Import for LLM (using Ollama)
try:
    import ollama
    OLLAMA_AVAILABLE = True
except ImportError as e:
    print(f"Ollama imports failed: {e}")
    OLLAMA_AVAILABLE = False


class MCPRequest(BaseModel):
    operation: str  # 'query', 'insert', 'update', 'delete', 'llm', 'hybrid'
    source: str     # 'sqlite', 'mongodb', 'llm'
    collection: Optional[str] = None  # For MongoDB operations
    data: Optional[Dict[str, Any]] = None
    query: Optional[Dict[str, Any]] = None
    llm_prompt: Optional[str] = None


class MCPResponse(BaseModel):
    success: bool
    data: Any = None
    message: Optional[str] = None


class MCPDatabase:
    def __init__(self):
        self.mongo_client = None
        self.mongo_db = None
        self.setup_mongo_connection()
    
    def setup_mongo_connection(self):
        if MONGO_AVAILABLE:
            try:
                mongo_url = os.getenv("MONGODB_URL", "mongodb://localhost:27017/vps_mcp_db")
                self.mongo_client = AsyncIOMotorClient(mongo_url)
                self.mongo_db = self.mongo_client.get_database()
                print("MongoDB connected successfully")
            except Exception as e:
                print(f"Failed to connect to MongoDB: {e}")
                self.mongo_client = None
                self.mongo_db = None
        else:
            print("MongoDB not available")
    
    def get_db_session(self) -> Session:
        """Get SQLite database session"""
        if SQLITE_AVAILABLE and SessionLocal:
            return SessionLocal()
        else:
            raise Exception("SQLite not available")
    
    async def query_mongo(self, collection_name: str, query: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Query MongoDB collection"""
        if not MONGO_AVAILABLE or not self.mongo_db:
            return [{"error": "MongoDB not available"}]
        
        try:
            collection = self.mongo_db[collection_name]
            if query is None:
                query = {}
            cursor = collection.find(query)
            results = []
            async for document in cursor:
                # Convert ObjectId to string
                if "_id" in document:
                    document["_id"] = str(document["_id"])
                results.append(document)
            return results
        except Exception as e:
            return [{"error": str(e)}]
    
    async def insert_mongo(self, collection_name: str, data: Dict[str, Any]) -> str:
        """Insert data into MongoDB collection"""
        if not MONGO_AVAILABLE or not self.mongo_db:
            return "MongoDB not available"
        
        try:
            collection = self.mongo_db[collection_name]
            result = await collection.insert_one(data)
            return str(result.inserted_id)
        except Exception as e:
            return str(e)
    
    async def update_mongo(self, collection_name: str, query: Dict[str, Any], update_data: Dict[str, Any]) -> int:
        """Update documents in MongoDB collection"""
        if not MONGO_AVAILABLE or not self.mongo_db:
            return 0
        
        try:
            collection = self.mongo_db[collection_name]
            result = await collection.update_many(query, {"$set": update_data})
            return result.modified_count
        except Exception as e:
            print(f"Error updating MongoDB: {e}")
            return 0
    
    async def delete_mongo(self, collection_name: str, query: Dict[str, Any]) -> int:
        """Delete documents from MongoDB collection"""
        if not MONGO_AVAILABLE or not self.mongo_db:
            return 0
        
        try:
            collection = self.mongo_db[collection_name]
            result = await collection.delete_many(query)
            return result.deleted_count
        except Exception as e:
            print(f"Error deleting from MongoDB: {e}")
            return 0


class MCPHandler:
    
    def handle_sqlite_operation(self, operation: str, table: str, data: Dict[str, Any] = None, query: Dict[str, Any] = None):
        """Handle SQLite operations"""
        if not SQLITE_AVAILABLE:
            return {"error": "SQLite not available"}
        
        try:
            db_session = self.db.get_db_session()
        except Exception as e:
            return {"error": f"Failed to get database session: {e}"}
        
        try:
            if table == "clients":
                if operation == "query":
                    if query and "id" in query:
                        client = crud.get_client(db_session, query["id"])
                        return client.__dict__ if client else None
                    else:
                        active = query.get("active") if query else None
                        clients = crud.list_clients(db_session, active=active)
                        return [client.__dict__ for client in clients]
                elif operation == "insert":
                    client_schema = schemas.ClientCreate(**data)
                    client = crud.create_client(db_session, client_schema)
                    return client.__dict__
                elif operation == "update":
                    if not data or "id" not in data:
                        return {"error": "Client ID required for update"}
                    client_id = data.pop("id")
                    client = crud.get_client(db_session, client_id)
                    if client:
                        client_update = schemas.ClientUpdate(**{k: v for k, v in data.items() if v is not None})
                        updated_client = crud.update_client(db_session, client, client_update)
                        return updated_client.__dict__
                    else:
                        return {"error": "Client not found"}
                elif operation == "delete":
                    client_id = query["id"] if query and "id" in query else (data["id"] if data and "id" in data else None)
                    if client_id:
                        client = crud.get_client(db_session, client_id)
                        if client:
                            crud.delete_client(db_session, client_id)
                            return {"message": "Client deleted successfully"}
                        else:
                            return {"error": "Client not found"}
                    else:
                        return {"error": "Client ID required for delete"}
            
            elif table == "invoices":
                if operation == "query":
                    client_id = query.get("client_id") if query else None
                    status = query.get("status") if query else None
                    invoices = crud.list_invoices(db_session, client_id=client_id, status=status)
                    return [invoice.__dict__ for invoice in invoices]
                elif operation == "insert":
                    invoice_schema = schemas.InvoiceCreate(**data)
                    invoice = crud.create_invoice(db_session, invoice_schema)
                    return invoice.__dict__
                elif operation == "update":
                    if not data or "id" not in data:
                        return {"error": "Invoice ID required for update"}
                    invoice_id = data.pop("id")
                    invoice = crud.get_invoice(db_session, invoice_id)
                    if invoice:
                        invoice_update = schemas.InvoiceUpdate(**{k: v for k, v in data.items() if v is not None})
                        updated_invoice = crud.update_invoice(db_session, invoice, invoice_update)
                        return updated_invoice.__dict__
                    else:
                        return {"error": "Invoice not found"}
                elif operation == "delete":
                    invoice_id = query["id"] if query and "id" in query else (data["id"] if data and "id" in data else None)
                    if invoice_id:
                        invoice = crud.get_invoice(db_session, invoice_id)
                        if invoice:
                            crud.delete_invoice(db_session, invoice_id)
                            return {"message": "Invoice deleted successfully"}
                        else:
                            return {"error": "Invoice not found"}
                    else:
                        return {"error": "Invoice ID required for delete"}
                        
        except Exception as e:
            return {"error": str(e)}
        finally:
            if 'db_session' in locals():
                db_session.close()
    
    async def handle_mongo_operation(self, operation: str, collection: str, data: Dict[str, Any] = None, query: Dict[str, Any] = None):
        """Handle MongoDB operations"""
        if operation == "query":
            return await self.db.query_mongo(collection, query)
        elif operation == "insert":
            result_id = await self.db.insert_mongo(collection, data)
            return {"inserted_id": result_id}
        elif operation == "update":
            updated_count = await self.db.update_mongo(collection, query, data)
            return {"updated_count": updated_count}
        elif operation == "delete":
            deleted_count = await self.db.delete_mongo(collection, query)
            return {"deleted_count": deleted_count}
        else:
            return {"error": f"Unknown MongoDB operation: {operation}"}
    
    def __init__(self):
        self.db = MCPDatabase()
        
        # Initialize Ollama (if available)
        if OLLAMA_AVAILABLE:
            try:
                # Get model from environment variable, default to 'llama3'
                self.ollama_model = os.getenv("OLLAMA_MODEL", "llama3")
                # Check if Ollama server is running by making a test request
                ollama.chat(model=self.ollama_model, messages=[{'role': 'user', 'content': 'test'}], options={'num_predict': 1, 'temperature': 0.3})
                print(f"Ollama configured successfully with model '{self.ollama_model}'")
            except Exception as e:
                print(f"Failed to configure Ollama: {e}")
                self.ollama_model = None
        else:
            print("Ollama not available")
            self.ollama_model = None
        
        # Create a thread pool executor for blocking Ollama calls
        self.ollama_executor = ThreadPoolExecutor(max_workers=5)
    
    async def handle_llm_request(self, prompt: str):
        """Handle LLM request using Ollama"""
        if not OLLAMA_AVAILABLE or not self.ollama_model:
            error_msg = "Ollama not configured or not available"
            print(f"DEBUG: {error_msg}")  # Add debug logging
            return {"error": error_msg}
        
        try:
            # Run the Ollama call in a thread pool to avoid blocking the async event loop
            loop = asyncio.get_event_loop()
            # Prepare the Ollama call for ChatGPT-style responses
            ollama_params = {
                'model': self.ollama_model,
                'messages': [{
                    'role': 'system',
                    'content': 'You are a helpful VPS support assistant. Be concise yet comprehensive. Use bullet points for lists. Include all key information but avoid unnecessary elaboration. Structure responses clearly with brief explanations. Stay professional and focused on VPS-related topics only.'
                }, {
                    'role': 'user', 
                    'content': prompt
                }],
                'options': {
                    'temperature': 0.3,        # Balanced creativity and consistency
                    'num_predict': 500,        # Optimal length for structured responses
                    'top_p': 0.8,              # Good balance for quality
                    'top_k': 25,               # Focused token selection
                    'repeat_penalty': 1.15,    # Prevent repetition
                    'num_ctx': 1536,           # Sufficient context
                    'num_batch': 6,            # Balanced processing
                    'num_keep': 4,             # Maintain some context
                    'num_thread': -1           # Use all threads
                },
                'keep_alive': '30m'            # Keep model loaded longer
            }
            
            response = await loop.run_in_executor(
                self.ollama_executor,
                lambda params=ollama_params: ollama.chat(**params)
            )
            result_content = response['message']['content']
            if result_content and result_content.strip():
                return {"response": result_content}
            else:
                return {"error": "Ollama returned empty response"}
        except Exception as e:
            error_msg = f"Error in Ollama request: {str(e)}"
            print(f"DEBUG: {error_msg}")  # Add debug logging
            return {"error": error_msg}
    
    def extract_entities_from_prompt(self, prompt: str) -> dict:
        """Extract entities like client names, IDs, invoice info from a prompt"""
        import re
        
        entities = {}
        
        # Look for potential client IDs (UUID like)
        client_id_pattern = r'[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}'
        client_ids = re.findall(client_id_pattern, prompt.lower())
        if client_ids:
            entities['client_ids'] = client_ids
        
        # Look for potential client names (words that might be names)
        # Look for keywords related to clients, invoices, etc.
        if any(keyword in prompt.lower() for keyword in ['client', 'customer', 'name', 'email']):
            # Extract potential names (sequences of 2+ capitalized words)
            names = re.findall(r'\b[A-Z][a-z]+\s[A-Z][a-z]+\b', prompt)
            if names:
                entities['names'] = names
        
        # Look for invoice related keywords
        if any(keyword in prompt.lower() for keyword in ['invoice', 'billing', 'payment', 'due', 'amount']):
            entities['invoice_related'] = True
        
        # Look for plan related keywords
        if any(keyword in prompt.lower() for keyword in ['plan', 'subscription', 'renew', 'upgrade', 'vps']):
            entities['plan_related'] = True
            
        return entities
    
    def search_faq_in_db(self, prompt: str):
        """Search FAQ table for similar questions"""
        if not SQLITE_AVAILABLE:
            return []
        
        db_session = None
        try:
            db_session = self.db.get_db_session()
            # Search for FAQs that match the prompt
            from app.models import FAQ
            import re
            
            # First try exact matches
            faqs = db_session.query(FAQ).filter(
                FAQ.question.ilike(f"%{prompt}%") | 
                FAQ.answer.ilike(f"%{prompt}%")
            ).limit(5).all()
            
            # If no exact matches, try keyword matching
            if not faqs:
                # Extract keywords from prompt
                keywords = re.findall(r'\b\w{4,}\b', prompt.lower())  # Get words with 4+ chars
                if keywords:
                    keyword_matches = []
                    for kw in keywords[:3]:  # Limit to first 3 keywords
                        kw_faqs = db_session.query(FAQ).filter(
                            FAQ.question.ilike(f"%{kw}%") | 
                            FAQ.answer.ilike(f"%{kw}%")
                        ).limit(3).all()
                        keyword_matches.extend(kw_faqs)
                    
                    # Remove duplicates while preserving order
                    seen_ids = set()
                    faqs = []
                    for faq in keyword_matches:
                        if faq.id not in seen_ids:
                            faqs.append(faq)
                            seen_ids.add(faq.id)
            
            results = []
            for faq in faqs:
                results.append({
                    "question": faq.question,
                    "answer": faq.answer,
                    "category": faq.category
                })
            
            return results
        except Exception as e:
            return []
        finally:
            if db_session:
                db_session.close()
    
    async def handle_hybrid_request(self, prompt: str):
        """Handle requests by checking DB first, then LLM if needed"""
        # First, try to extract entities from the prompt
        entities = self.extract_entities_from_prompt(prompt)
        
        db_results = []
        
        # If we found potential client IDs, look them up
        if entities.get('client_ids'):
            for client_id in entities['client_ids']:
                if SQLITE_AVAILABLE:
                    db_session = None
                    try:
                        db_session = self.db.get_db_session()
                        from app.models import Client
                        client = db_session.query(Client).filter(Client.id == client_id).first()
                        if client:
                            client_dict = {c.name: getattr(client, c.name) for c in client.__table__.columns}
                            db_results.append({
                                "type": "client",
                                "data": client_dict
                            })
                    except Exception:
                        pass
                    finally:
                        if db_session:
                            db_session.close()
        
        # If we found potential names, look them up
        if entities.get('names'):
            for name in entities['names']:
                if SQLITE_AVAILABLE:
                    db_session = None
                    try:
                        db_session = self.db.get_db_session()
                        from sqlalchemy import func
                        from app.models import Client
                        client = db_session.query(Client).filter(
                            func.lower(Client.name).contains(name.lower())
                        ).first()
                        if client:
                            client_dict = {c.name: getattr(client, c.name) for c in client.__table__.columns}
                            db_results.append({
                                "type": "client",
                                "data": client_dict
                            })
                    except Exception:
                        pass
                    finally:
                        if db_session:
                            db_session.close()
        
        # Search for invoice-related data if needed
        if entities.get('invoice_related') and SQLITE_AVAILABLE:
            db_session = None
            try:
                db_session = self.db.get_db_session()
                from app.models import Invoice, Client
                # Only search for specific invoice-related information
                # Look for invoices with specific status, amounts, etc.
                
                # If prompt contains specific amount information
                import re
                amount_matches = re.findall(r'\d+', prompt)
                for amount in amount_matches:
                    if len(amount) >= 3:  # Likely an amount in cents
                        invoices = db_session.query(Invoice).filter(Invoice.amount_cents == int(amount)).limit(5).all()
                        for invoice in invoices:
                            client = db_session.query(Client).filter(Client.id == invoice.client_id).first()
                            invoice_dict = {c.name: getattr(invoice, c.name) for c in invoice.__table__.columns}
                            client_dict = {c.name: getattr(client, c.name) for c in client.__table__.columns} if client else {}
                            db_results.append({
                                "type": "invoice",
                                "data": {
                                    **invoice_dict,
                                    "client": client_dict
                                }
                            })
                
                # If prompt contains status information
                if 'pending' in prompt.lower() or 'paid' in prompt.lower() or 'overdue' in prompt.lower():
                    status_matches = []
                    if 'pending' in prompt.lower():
                        status_matches.append('pending')
                    if 'paid' in prompt.lower():
                        status_matches.append('paid')
                    if 'overdue' in prompt.lower():
                        status_matches.append('overdue')
                    
                    for status in status_matches:
                        invoices = db_session.query(Invoice).filter(Invoice.status == status).limit(5).all()
                        for invoice in invoices:
                            client = db_session.query(Client).filter(Client.id == invoice.client_id).first()
                            invoice_dict = {c.name: getattr(invoice, c.name) for c in invoice.__table__.columns}
                            client_dict = {c.name: getattr(client, c.name) for c in client.__table__.columns} if client else {}
                            db_results.append({
                                "type": "invoice",
                                "data": {
                                    **invoice_dict,
                                    "client": client_dict
                                }
                            })
            except Exception:
                pass
            finally:
                if db_session:
                    db_session.close()
        
        # Search for plan-related data if needed
        if entities.get('plan_related') and SQLITE_AVAILABLE:
            db_session = None
            try:
                db_session = self.db.get_db_session()
                from app.models import VPSPlan
                # Search for VPS plans
                plans = db_session.query(VPSPlan).limit(10).all()
                
                relevant_plans = []
                for plan in plans:
                    plan_dict = {c.name: getattr(plan, c.name) for c in plan.__table__.columns}
                    # Check if any plan attribute matches the prompt
                    plan_text = ' '.join([str(v) for v in plan_dict.values() if v is not None]).lower()
                    if any(keyword in plan_text for keyword in prompt.lower().split()):
                        relevant_plans.append(plan_dict)
                
                if relevant_plans:
                    db_results.append({
                        "type": "vps_plan",
                        "data": relevant_plans
                    })
            except Exception:
                pass
            finally:
                if db_session:
                    db_session.close()
        
        # Search FAQ for common questions (always do this for any query)
        faq_results = self.search_faq_in_db(prompt)
        if faq_results:
            db_results.append({
                "type": "faq",
                "data": faq_results
            })
        
        # If we found DB results (including FAQ), handle them appropriately
        if db_results:
            # For complex queries that need both DB data and reasoning, use hybrid approach
            if any(keyword in prompt.lower() for keyword in ['compare', 'analyze', 'why', 'how', 'suggest', 'recommend']):
                # Prepare context for the LLM based on DB results
                db_context_parts = []
                for result in db_results[:3]:  # Limit to first 3 results to avoid too much context
                    if result['type'] == 'client':
                        client = result['data']
                        db_context_parts.append(f"Client: {client.get('name', 'N/A')} (ID: {client.get('id', 'N/A')}), Plan: {client.get('plan', 'N/A')}, Active: {client.get('active', 'N/A')}")
                    elif result['type'] == 'invoice':
                        invoice = result['data']
                        client_info = invoice.get('client', {})
                        db_context_parts.append(f"Invoice: Amount {invoice.get('amount_cents', 'N/A')} cents, Status: {invoice.get('status', 'N/A')}, Due: {invoice.get('due_date', 'N/A')}, Client: {client_info.get('name', 'N/A') if client_info else 'N/A'}")
                    elif result['type'] == 'faq':
                        faqs = result['data']
                        for faq in faqs[:2]:  # Limit FAQ results
                            db_context_parts.append(f"FAQ: {faq['question'][:100]}... Answer: {faq['answer'][:200]}...")
                    elif result['type'] == 'vps_plan':
                        plans = result['data']
                        for plan in plans[:2]:  # Limit plan results
                            db_context_parts.append(f"VPS Plan: {plan.get('name', 'N/A')}, CPU: {plan.get('cpu_cores', 'N/A')} cores, RAM: {plan.get('ram_gb', 'N/A')}GB")
                
                db_context = "Relevant database information: " + "; ".join(db_context_parts)
                enhanced_prompt = f"{db_context}\n\nBased on this information and your general knowledge, please answer the following question: {prompt}"
                
                llm_response = await self.handle_llm_request(enhanced_prompt)
                
                # Check if LLM response contains an error
                if isinstance(llm_response, dict) and "error" in llm_response:
                    return {
                        "source": "hybrid_error",
                        "db_results": db_results,
                        "error": llm_response["error"],
                        "message": f"Found database results but LLM processing failed: {llm_response['error']}"
                    }
                
                return {
                    "source": "hybrid",
                    "db_results": db_results,
                    "llm_response": llm_response.get("response", ""),
                    "message": "Combined database and LLM results"
                }
            
            # For FAQ queries, return FAQ results directly since they're pre-written answers
            elif any(result['type'] == 'faq' for result in db_results):
                # Find FAQ results and return them directly
                faq_responses = []
                for result in db_results:
                    if result['type'] == 'faq':
                        faqs = result['data']
                        for faq in faqs:
                            faq_responses.append(f"Question: {faq['question']}\nAnswer: {faq['answer']}")
                
                if faq_responses:
                    return {
                        "source": "database",
                        "data": faq_responses,
                        "message": "Found relevant FAQ information in the database."
                    }
                else:
                    # This shouldn't happen but let's handle it gracefully
                    return {
                        "source": "database",
                        "data": db_results,
                        "message": "Found relevant information in the database."
                    }
            
            # For simple factual queries, return DB results directly
            else:
                return {
                    "source": "database",
                    "data": db_results,
                    "message": "Found relevant information in the database."
                }
        
        # If no DB results found, fall back to LLM
        else:
            llm_response = await self.handle_llm_request(prompt)
            
            # Check if LLM response contains an error
            if isinstance(llm_response, dict) and "error" in llm_response:
                return {
                    "source": "llm_error", 
                    "error": llm_response["error"],
                    "message": f"LLM processing failed: {llm_response['error']}"
                }
            
            return {
                "source": "llm",
                "data": llm_response,
                "message": "Answer generated by LLM"
            }
    
    async def process_request(self, request: MCPRequest) -> MCPResponse:
        """Process MCP request and return response"""
        try:
            if request.source == "sqlite":
                result = self.handle_sqlite_operation(
                    operation=request.operation,
                    table=request.collection,
                    data=request.data,
                    query=request.query
                )
                return MCPResponse(success=True, data=result)
            
            elif request.source == "mongodb":
                result = await self.handle_mongo_operation(
                    operation=request.operation,
                    collection=request.collection,
                    data=request.data,
                    query=request.query
                )
                return MCPResponse(success=True, data=result)
            
            elif request.source == "llm":
                if request.llm_prompt:
                    # Check if this is a hybrid request by looking at the operation
                    if request.operation == "hybrid":
                        result = await self.handle_hybrid_request(request.llm_prompt)
                    else:
                        result = await self.handle_llm_request(request.llm_prompt)
                    return MCPResponse(success=True, data=result)
                else:
                    return MCPResponse(success=False, message="LLM prompt is required")
            
            else:
                return MCPResponse(success=False, message=f"Unknown source: {request.source}")
        
        except Exception as e:
            return MCPResponse(success=False, message=str(e))


# Initialize the MCP handler
mcp_handler = MCPHandler()

app = FastAPI(
    title="MCP Server for VPS Management System",
    timeout=15.0  # Set faster timeout
)

@app.post("/mcp", response_model=MCPResponse)
async def mcp_endpoint(request: MCPRequest):
    """Main MCP endpoint"""
    return await mcp_handler.process_request(request)

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

# Shutdown event to properly close connections
@app.on_event("shutdown")
def shutdown_event():
    # Close MongoDB connection if available
    if mcp_handler.db.mongo_client:
        mcp_handler.db.mongo_client.close()
    # Shutdown the Ollama executor
    if hasattr(mcp_handler, 'ollama_executor'):
        mcp_handler.ollama_executor.shutdown(wait=True)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)