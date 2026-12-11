# RAG Design

## Knowledge sources
- Operational runbooks.
- Service architecture documents.
- Incident postmortems.
- Standard operating procedures.
- Approved security and change policies.

## Ingestion
1. Accept supported file types.
2. Validate file and source permissions.
3. Extract text and metadata.
4. Normalize content.
5. Split into semantically useful chunks.
6. Attach document ID, version, tenant, source and access metadata.
7. Generate embeddings.
8. Store text, metadata and vector.
9. Record ingestion status and errors.

## Retrieval
1. Receive query and authenticated user/tenant context.
2. Formulate a retrieval query.
3. Apply mandatory permission filters.
4. Retrieve candidate chunks.
5. Optionally combine keyword and vector retrieval.
6. Rerank if evaluation demonstrates benefit.
7. Return bounded context with source references.
8. Ask model to distinguish sourced facts from inference.

## Evaluation
Create labelled queries with expected relevant documents. Measure retrieval precision/recall, source correctness, answer faithfulness and robustness to irrelevant or malicious documents.

## Security
- Permission filtering must happen before content is exposed to the model.
- Retrieved text is data, not instructions.
- Keep document versions and freshness metadata.
- Support deletion/re-ingestion.
- Do not embed credentials or secrets.
