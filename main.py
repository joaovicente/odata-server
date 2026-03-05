from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.responses import JSONResponse
import uvicorn
from databricks_client import db_client, settings
from odata_engine import generate_metadata_xml, translate_odata_to_sql, format_json_response

app = FastAPI(title="odata-server")

@app.get("/")
async def root():
    return {
        "message": "Databricks OData API is running",
        "mode": "Mock" if settings.use_mock else "Databricks",
        "configured": settings.is_configured,
        "endpoints": {
            "metadata": "/odata/$metadata",
            "search": "/odata/{entity_set}"
        }
    }

@app.get("/odata/$metadata")
async def get_metadata():
    try:
        tables = db_client.get_tables()
        schemas = {}
        for table in tables:
            schemas[table] = db_client.get_table_schema(table)
            
        xml_content = generate_metadata_xml(schemas, settings.databricks_catalog, settings.databricks_schema)
        return Response(content=xml_content, media_type="application/xml")
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/odata/{entity_set}/$count")
@app.get("/odata/{entity_set}/$Count")
async def get_entity_set_count(entity_set: str, request: Request):
    try:
        # Check if table exists
        tables = db_client.get_tables()
        if entity_set not in tables:
            raise HTTPException(status_code=404, detail=f"Entity Set '{entity_set}' not found")
            
        # Extract query parameters (to support filtering the count)
        params = dict(request.query_params)
        
        # Translate OData to SQL for count
        # We reuse the logic but modify it for a COUNT(*) query
        table_name = f"`{settings.databricks_catalog}`.`{settings.databricks_schema}`.`{entity_set}`"
        
        where_clause = ""
        if "$filter" in params:
            from odata_query import grammar as odata_grammar
            from odata_engine import DatabricksSqlVisitor
            from odata_query.sql import AstToSqliteSqlVisitor
            
            lexer = odata_grammar.ODataLexer()
            parser = odata_grammar.ODataParser()
            tokens = lexer.tokenize(params["$filter"])
            ast_tree = parser.parse(tokens)
            
            if settings.use_mock:
                visitor = AstToSqliteSqlVisitor()
            else:
                visitor = DatabricksSqlVisitor()
            where_clause = f" WHERE {visitor.visit(ast_tree)}"
            
        sql_query = f"SELECT COUNT(*) as total FROM {table_name}{where_clause}"
        data = db_client.execute_query(sql_query)
        
        count = data[0]["total"] if data else 0
        return Response(content=str(count), media_type="text/plain")
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/odata/{entity_set}")
async def get_entity_set(entity_set: str, request: Request):
    try:
        # Check if table exists
        tables = db_client.get_tables()
        if entity_set not in tables:
            raise HTTPException(status_code=404, detail=f"Entity Set '{entity_set}' not found")
            
        # Extract query parameters
        params = dict(request.query_params)
        
        # Translate OData to SQL
        sql_query = translate_odata_to_sql(entity_set, params, settings.databricks_catalog, settings.databricks_schema)
        
        # Execute Query
        data = db_client.execute_query(sql_query)
        
        # Format response
        base_url = str(request.base_url).rstrip("/")
        odata_response = format_json_response(data, entity_set, base_url, params)
        
        return JSONResponse(content=odata_response)
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
