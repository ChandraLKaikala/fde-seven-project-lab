# Tutorial source map and free-mode decisions

Original roadmap: https://lnkd.in/p/gY8uH3Cs (Arabinda Pani, credited to Naman Pandey). The seven links were resolved to the exact YouTube IDs in the README. Course descriptions, published chapter outlines and linked documentation were consulted; this is not a claim to have reproduced every minute of the 59+ hours of instruction.

| Course | Original source / companion | This lab's free-mode boundary |
|---|---|---|
| Business analysis | https://youtu.be/8y_nrf2g76c | Simulated stakeholder discovery; no invented real meetings/results |
| Document review | https://learn.datalumina.com/docs/invoice-review | Same business use case and FastAPI, React, SQLite; local PDF/OCR + optional Ollama stand in for Azure Document Intelligence / Azure OpenAI. Optional Azure Document Intelligence and Azure OpenAI adapter included; services and Container Apps not provisioned. |
| Python API | https://github.com/Sanjeev-Thiyagarajan/fastapi-course | Social-post CRUD, users, votes, OAuth2 JWT, SQLAlchemy, PostgreSQL option. Modern package versions and independently written models. |
| RAG | https://github.com/pdichone/production-course-main-code and https://github.com/pdichone/fcc-production-rag-part-6 | Chroma, LangChain and Ollama embeddings; role-filtered hybrid retrieval, logging, optional LangSmith. Supabase/pgvector, GraphRAG, multimodal and advanced scaling chapters are outside this baseline. |
| Agents | https://github.com/entbappy/Complete-Agentic-AI-Course | LangGraph + LangChain local model, state, checkpointing, tools, approval, travel planner over synthetic data; AWS/Render and all course exercises not reproduced. |
| Evaluations | https://ai.engineer/talks/9iN-cPnp7xg-evals-workshop-mastering-ai-evaluation | Changelog generator, offline scoring, traces and feedback, optional Braintrust SDK (requires account/API key). No claims about hosted experiments. |
| Docker | https://youtu.be/lEcULR30-GM | React/Go/MongoDB, Dockerfiles, Compose, CI/CD; local host substitutes for paid Hostinger, CI builds and smoke-tests images; no registry push configured. Pages hosts an interactive browser-local adaptation; the actual Go/MongoDB stack runs through Docker. |

All implementation code here is newly written rather than copied from course repositories. Follow the instructors' original projects and licenses for complete lessons. Software has no required paid API, but hardware, electricity, internet, provider quotas and applicable licensing remain the user's responsibility.
