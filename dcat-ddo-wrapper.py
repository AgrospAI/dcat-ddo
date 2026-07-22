from logging import log, INFO
import requests
from flask import Flask, jsonify
from pyld import jsonld
import os

app = Flask(__name__)

TARGET_API_BASE = os.getenv("TARGET_API_BASE", "https://aquarius.pontus-x.eu/api/aquarius/assets/ddo/")

JSONLD_TRANSFORM_CONTEXT = {
    "@context": {
        "@version": 1.1,
        "@vocab": "https://pontus-x/vocab/",
        "pontus-x": "https://pontus-x/vocab/",
        "dct": "http://purl.org/dc/terms/",
        "dcat": "http://www.w3.org/ns/dcat#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
        "foaf": "http://xmlns.com/foaf/0.1/",
        "skos": "http://www.w3.org/2004/02/skos/core#",
        "geo": "http://www.opengis.net/ont/geosparql#",
        "bna": "http://data.europa.eu/bna/",
        "vcard": "http://www.w3.org/2006/vcard/ns#",
        "r5r": "http://data.europa.eu/r5r/",
        "eli": "http://data.europa.eu/eli/ontology#",

        "id": "@id",
        "metadata": "@nest",
        "additionalInformation": "@nest",
        "name": "dct:title",
        "author": "dct:creator",
        "description": "dct:description",
        "tags": "dcat:keyword",
        "categories": "dcat:theme",
        "license": "dct:license",
        "version": "dcat:version",
        "credentials": "dct:accessRights",
        "copyrightHolder": "dct:rightsHolder",
        "serviceEndpoint": "dcat:endpointURL",
        "created": {
            "@id": "dct:issued",
            "@type": "xsd:dateTime"
        },
        "updated": {
            "@id": "dct:modified",
            "@type": "xsd:dateTime"
        },
        "type": {
            "@id": "@type",
            "@type": "@id"
        },
        "Dataset": "dcat:Dataset",
        "Compute": "dcat:DataService"
    }
}

JSONLD_CONTEXT_FRAME = {
    "@context": {
        "dct": "http://purl.org/dc/terms/",
        "dcat": "http://www.w3.org/ns/dcat#",
        "skos": "http://www.w3.org/2004/02/skos/core#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "pontus-x": "https://pontus-x/vocab/",
        "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
        "foaf": "http://xmlns.com/foaf/0.1/",
        "geo": "http://www.opengis.net/ont/geosparql#",
        "bna": "http://data.europa.eu/bna/",
        "vcard": "http://www.w3.org/2006/vcard/ns#",
        "r5r": "http://data.europa.eu/r5r/",
        "eli": "http://data.europa.eu/eli/ontology#"
    },
    "@type": [ "dcat:Dataset", "pontus-x:Algorithm" ]
}

JSONLD_CONTEXT_OUTPUT = {
    "@context": {
        "dct": "http://purl.org/dc/terms/",
        "dcat": "http://www.w3.org/ns/dcat#",
        "skos": "http://www.w3.org/2004/02/skos/core#",
        "xsd": "http://www.w3.org/2001/XMLSchema#",
        "pontus-x": "https://pontus-x/vocab/",
        "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
        "foaf": "http://xmlns.com/foaf/0.1/",
        "geo": "http://www.opengis.net/ont/geosparql#",
        "bna": "http://data.europa.eu/bna/",
        "vcard": "http://www.w3.org/2006/vcard/ns#",
        "r5r": "http://data.europa.eu/r5r/",
        "eli": "http://data.europa.eu/eli/ontology#"
    }
}

def capitalize_type_values(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'type' and isinstance(v, str):
                obj[k] = v.capitalize()
            else:
                capitalize_type_values(v)
    elif isinstance(obj, list):
        for item in obj:
            capitalize_type_values(item)

def fix_uris(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == 'id' and isinstance(v, str):
                obj[k] = "urn:" + v
            else:
                fix_uris(v)
    elif isinstance(obj, list):
        for item in obj:
            fix_uris(item)

def transform_author_to_agent(obj):
    if isinstance(obj, dict):
        if 'author' in obj and isinstance(obj['author'], str):
            obj['author'] = {
                "@type": "foaf:Agent",
                "foaf:name": obj['author']
            }
        for k, v in obj.items():
            transform_author_to_agent(v)
    elif isinstance(obj, list):
        for item in obj:
            transform_author_to_agent(item)

def transform_service_endpoint_to_resource(obj):
    if isinstance(obj, dict):
        if 'serviceEndpoint' in obj and isinstance(obj['serviceEndpoint'], str):
            obj['dct:title'] = obj['serviceEndpoint']
            obj['serviceEndpoint'] = {
                "@id": obj['serviceEndpoint'],
                "@type": "rdfs:Resource"
            }
        for k, v in obj.items():
            transform_service_endpoint_to_resource(v)
    elif isinstance(obj, list):
        for item in obj:
            transform_service_endpoint_to_resource(item)

def remove_empty_credentials(obj):
    if isinstance(obj, dict):
        if 'credentials' in obj and obj['credentials'] == {'allow': [], 'deny': []}:
            del obj['credentials']
        for k, v in obj.items():
            remove_empty_credentials(v)
    elif isinstance(obj, list):
        for item in obj:
            remove_empty_credentials(item)

def propagate_hvd_to_service(obj, hvdCategory=None, applicableLegislation=None, creator=None):
    SERVICE_TYPES = ['dcat:DataService', 'https://www.w3.org/ns/dcat#DataService']
    if isinstance(obj, dict):
        if obj.get('@type') in SERVICE_TYPES:
            if hvdCategory:
                obj['r5r:hvdCategory'] = hvdCategory
            if applicableLegislation:
                obj['r5r:applicableLegislation'] = applicableLegislation
            if creator:
                obj['dcat:contactPoint'] = {
                    "@type": "vcard:Kind",
                    "vcard:fn": creator.get('foaf:name', '')
                }
            endpoint_url = obj.get('dcat:endpointURL')
            if isinstance(endpoint_url, dict) and '@id' in endpoint_url:
                obj['foaf:page'] = {
                    "@id": endpoint_url['@id'],
                    "@type": "foaf:Document"
                }
        for k, v in obj.items():
            propagate_hvd_to_service(v, hvdCategory, applicableLegislation, creator)
    elif isinstance(obj, list):
        for item in obj:
            propagate_hvd_to_service(item, hvdCategory, applicableLegislation, creator)

@app.route('/api/aquarius/assets/ddo/<assed_did>', methods=['GET'])
def proxy(assed_did):
    try:
        log(INFO, f"Transforming DDO for DID: {assed_did}")
        response = requests.get(f"{TARGET_API_BASE}/{assed_did}")
        response.raise_for_status()
        ddo = response.json()
        capitalize_type_values(ddo)
        fix_uris(ddo)
        remove_empty_credentials(ddo)
        transform_author_to_agent(ddo)
        transform_service_endpoint_to_resource(ddo)
        ddo["@context"] = JSONLD_TRANSFORM_CONTEXT["@context"]
        expanded = jsonld.expand(ddo)
        framed = jsonld.frame(expanded, JSONLD_CONTEXT_FRAME)
        compacted = jsonld.compact(framed, JSONLD_CONTEXT_OUTPUT)
        creator = compacted.get('dct:creator', {})
        if isinstance(creator, list):
            creator = creator[0] if creator else {}
        hvdCategory = compacted.get('r5r:hvdCategory')
        applicableLegislation = compacted.get('r5r:applicableLegislation')
        propagate_hvd_to_service(compacted, hvdCategory, applicableLegislation, creator)
        return jsonify(compacted), 200, {'Content-Type': 'application/ld+json'}
    except requests.exceptions.RequestException as e:
        return jsonify({
            "error": "Request failed",
            "details": str(e)
        }), getattr(e.response, 'status_code', 500)

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=8000)
