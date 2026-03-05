from lxml import etree
from typing import List, Dict, Any

TYPE_MAPPING = {
    "string": "Edm.String",
    "int": "Edm.Int32",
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
    
    entity_container = etree.SubElement(schema_node, f"{{{ns_edm}}}EntityContainer", Name="Container")
    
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
            
        etree.SubElement(entity_container, f"{{{ns_edm}}}EntitySet", Name=table_name, EntityType=f"{namespace}.{table_name}")
        
    return etree.tostring(edmx, pretty_print=True, xml_declaration=True, encoding="UTF-8").decode("utf-8")

# Test data
test_schema = {
    "Users": [{"column_name": "ID", "data_type": "int"}, {"column_name": "Name", "data_type": "string"}]
}
xml_output = generate_metadata_xml(test_schema, "cat", "sch")
with open("output_fixed.xml", "w", encoding="utf-8") as f:
    f.write(xml_output)
print("Output written to output_fixed.xml")
