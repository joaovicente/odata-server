from lxml import etree
from typing import List, Dict, Any
import odata_query.grammar as grammar
from odata_query import ast
from odata_query.sql import AstToSqlVisitor, AstToSqliteSqlVisitor
import sqlalchemy as sa
from databricks_client import settings

class DatabricksSqlVisitor(AstToSqlVisitor):
    def visit_Identifier(self, node: ast.Identifier) -> str:
        sql_id = f"`{node.name}`"
        if self.table_alias:
            sql_id = f"`{self.table_alias}`." + sql_id
        return sql_id

    def sqlfunc_length(self, arg: ast._Node) -> str:
        arg_sql = self.visit(arg)
        from odata_query import typing as odata_typing
        inferred_type = odata_typing.infer_type(arg)
        if inferred_type is ast.List:
            return f"SIZE({arg_sql})"
        return f"LENGTH({arg_sql})"

# Mapping Databricks/Spark types to OData (EDM) types
TYPE_MAPPING = {
    "string": "Edm.String",
    "int": "Edm.Int32",
    "integer": "Edm.Int32",
    "bigint": "Edm.Int64",
    "long": "Edm.Int64",
    "double": "Edm.Double",
    "float": "Edm.Single",
    "boolean": "Edm.Boolean",
    "timestamp": "Edm.DateTimeOffset",
    "date": "Edm.DateTimeOffset",
    "decimal": "Edm.Decimal",
    "binary": "Edm.Binary",
}

def generate_metadata_xml(tables_schema: Dict[str, List[Dict[str, str]]], catalog: str, schema: str) -> str:
    namespace = "Default"
    ns_edm = "http://docs.oasis-open.org/odata/ns/edm"
    ns_edmx = "http://docs.oasis-open.org/odata/ns/edmx"
    
    nsmap = {
        "edmx": ns_edmx
    }
    
    edmx = etree.Element(f"{{{ns_edmx}}}Edmx", Version="4.0", nsmap=nsmap)
    data_services = etree.SubElement(edmx, f"{{{ns_edmx}}}DataServices")
    
    schema_node = etree.SubElement(data_services, f"{{{ns_edm}}}Schema", Namespace=namespace, nsmap={None: ns_edm})
    
    # Add Vocabulary for Capabilities
    # This helps OData clients (like Excel/PowerBI/.NET) understand what the server supports
    # Define EntityTypes first
    for table_name, columns in tables_schema.items():
        entity_type = etree.SubElement(schema_node, f"{{{ns_edm}}}EntityType", Name=table_name)
        key_node = etree.SubElement(entity_type, f"{{{ns_edm}}}Key")
        key_col = next((c["column_name"] for c in columns if "id" in c["column_name"].lower()), columns[0]["column_name"])
        etree.SubElement(key_node, f"{{{ns_edm}}}PropertyRef", Name=key_col)
        
        for col in columns:
            col_name = col["column_name"]
            col_type = col["data_type"].lower()
            edm_type = TYPE_MAPPING.get(col_type, "Edm.String")
            etree.SubElement(entity_type, f"{{{ns_edm}}}Property", Name=col_name, Type=edm_type, Nullable="true")

    # Add Annotations before EntityContainer
    for table_name in tables_schema.keys():
        annotations = etree.SubElement(schema_node, f"{{{ns_edm}}}Annotations", Target=f"{namespace}.Container/{table_name}")
        annotation = etree.SubElement(annotations, f"{{{ns_edm}}}Annotation", Term="Org.OData.Capabilities.V1.CountRestrictions")
        record = etree.SubElement(annotation, f"{{{ns_edm}}}Record")
        etree.SubElement(record, f"{{{ns_edm}}}PropertyValue", Property="Countable", Bool="true")

    # Finally define EntityContainer
    entity_container = etree.SubElement(schema_node, f"{{{ns_edm}}}EntityContainer", Name="Container")
    for table_name in tables_schema.keys():
        etree.SubElement(entity_container, f"{{{ns_edm}}}EntitySet", Name=table_name, EntityType=f"{namespace}.{table_name}")
        
    return etree.tostring(edmx, pretty_print=True, xml_declaration=True, encoding="UTF-8").decode("utf-8")

def translate_odata_to_sql(entity_set: str, params: Dict[str, str], catalog: str, schema: str) -> str:
    """
    Translates OData query parameters to a SQL string for Databricks.
    """
    table_name = f"`{catalog}`.`{schema}`.`{entity_set}`"
    
    where_clause = ""
    if "$filter" in params:
        lexer = grammar.ODataLexer()
        parser = grammar.ODataParser()
        tokens = lexer.tokenize(params["$filter"])
        ast_tree = parser.parse(tokens)
        
        if settings.use_mock:
            visitor = AstToSqliteSqlVisitor()
        else:
            visitor = DatabricksSqlVisitor()
            
        where_clause = f" WHERE {visitor.visit(ast_tree)}"

    orderby_clause = ""
    if "$orderby" in params:
        orderby_clause = f" ORDER BY {params['$orderby']}"

    limit_clause = ""
    if "$top" in params:
        limit_clause = f" LIMIT {params['$top']}"
        if "$skip" in params:
            limit_clause += f" OFFSET {params['$skip']}"

    select_clause = "*"
    if "$select" in params:
        select_clause = params["$select"]

    if "$count" in params and params["$count"] == "true":
        # We need to wrap the query to get the total count if requested
        # This is a simple implementation; more complex OData servers might run two queries.
        final_sql = f"SELECT {select_clause}, COUNT(*) OVER() as __odata_count FROM {table_name} {where_clause} {orderby_clause} {limit_clause}"
    else:
        final_sql = f"SELECT {select_clause} FROM {table_name} {where_clause} {orderby_clause} {limit_clause}"
    
    return final_sql

def format_json_response(data: List[Dict[str, Any]], entity_set: str, base_url: str, params: Dict[str, str] = None) -> Dict[str, Any]:
    response = {
        "@odata.context": f"{base_url}/odata/$metadata#{entity_set}",
        "value": data
    }
    
    if data and "__odata_count" in data[0]:
        response["@odata.count"] = data[0]["__odata_count"]
        # Remove the internal count field from the final rows
        for row in data:
            row.pop("__odata_count", None)
            
    return response
