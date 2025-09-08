# Domain-Specific FAQ Chatbot with Knowledge Graph Integration

Quick start
- Python 3.11+
- Neo4j 5+ running locally or remote.

1) Install
   pip install -r requirements.txt

2) Configure
   cp .env.example .env
   # Edit .env with your Neo4j and LLM credentials

3) Run API
   uvicorn src.app:app --reload --port 8000

4) Ingest sample data
   POST http://localhost:8000/ingest
   {
     "nodes": [
       { "labels": ["Entity"], "key": "pci", "properties": { "name": "PCI Compliance", "description": "Payment Card Industry compliance standard" } },
       { "labels": ["Concept"], "key": "encryption", "properties": { "name": "Encryption", "description": "Process of encoding information" } },
       { "labels": ["FAQ"], "key": "faq1", "properties": { "question": "What is PCI compliance?", "answer": "A standard to ensure secure handling of card data." } }
     ],
     "relationships": [
       { "start_key": "pci", "type": "RELATES_TO", "end_key": "encryption", "properties": { "context": "Encryption is relevant for PCI." } },
       { "start_key": "faq1", "type": "ANSWER_OF", "end_key": "pci", "properties": {} }
     ]
   }

5) Ask a question
   POST http://localhost:8000/chat
   {
     "messages": [{ "role": "user", "content": "Explain PCI compliance and its relation to encryption." }],
     "top_k": 5,
     "max_hops": 2
   }

Environment
- Set OPENAI_API_KEY or provider of your choice.
- Neo4j: NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD

Notes
- Citations return node properties and labels used to generate the answer.
- Extend retrieval logic (Cypher, embeddings) for better relevance.
- Add more labels and relation types as your domain expands.
