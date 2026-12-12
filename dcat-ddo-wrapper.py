from logging import log, INFO
import requests
from flask import Flask, jsonify
from pyld import jsonld
import os

app = Flask(__name__)

TARGET_API_BASE = os.getenv("TARGET_API_BASE", "https://ocean-node.agrospai.udl.cat/api/aquarius/assets/ddo/")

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
        "accessURL": "dcat:accessURL",
        "distributions": "dcat:distribution",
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
        "Compute": "dcat:DataService",
        "Distribution": "dcat:Distribution",
        "accessService": "dcat:accessService"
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

def normalize_v5_ddo(ddo):
    """Flatten an Aquarius DDO v5.x (Verifiable Credential) into the flat
    structure expected by the JSON-LD transformation context.

    v5 layout:
        {
          "@context": ["https://www.w3.org/ns/credentials/v2"],
          "id": "did:ope:...",
          "version": "5.0.0",
          "credentialSubject": {
            "id": "did:ope:...",
            "metadata": {"type": "dataset", "name": ..., "author": ...,
                         "tags": [...], "license": {"name": url},
                         "description": {"@value": ..., "@language": ...},
                         "additionalInformation": {...}},
            "services": [{"type": "access"|"compute", ...}],
            "credentials": {...}
          }
        }
    """
    subject = ddo.get('credentialSubject') or {}
    metadata = dict(subject.get('metadata') or {})

    flat = {
        'id': subject.get('id') or ddo.get('id'),
        'type': metadata.get('type', 'dataset'),
    }

    for key in ('name', 'author', 'description', 'tags', 'categories',
                'created', 'updated', 'copyrightHolder'):
        value = metadata.get(key)
        if key == 'description' and isinstance(value, dict):
            # @direction is not needed and is rejected by some RDF parsers.
            value = {k: v for k, v in value.items() if k != '@direction'}
        if value not in (None, '', [], {}):
            flat[key] = value

    # DDO/VC "version" is the metadata schema version, not the dataset
    # version; only expose it when the publisher set a dataset-level version.
    dataset_version = metadata.get('version')
    if dataset_version and dataset_version != ddo.get('version'):
        flat['version'] = dataset_version

    # license: v5 uses {"name": url}, v4 a plain string; expose a
    # dct:LicenseDocument node (SHACL expects a resource, not a literal).
    license_value = metadata.get('license')
    if isinstance(license_value, dict):
        license_value = license_value.get('name')
    if license_value:
        flat['license'] = {'@id': license_value, '@type': 'dct:LicenseDocument'}

    # Additional information carries GeoDCAT-AP / HVD properties; drop the
    # embedded JSON-LD context (already declared by the wrapper) and
    # Gaia-X-specific noise.
    additional_information = metadata.get('additionalInformation') or {}
    if isinstance(additional_information, dict):
        additional_information = dict(additional_information)
        additional_information.pop('@context', None)
        additional_information.pop('gaiaXInformation', None)
        if additional_information:
            flat['additionalInformation'] = additional_information

    # Any remaining metadata fields are kept as nested additional metadata.
    consumed = {'type', 'name', 'author', 'description', 'tags', 'categories',
                'created', 'updated', 'copyrightHolder', 'license', 'version',
                'additionalInformation'}
    leftovers = {k: v for k, v in metadata.items()
                 if k not in consumed and v not in (None, '', [], {})}
    if leftovers:
        flat.setdefault('additionalInformation', {}).update(leftovers)

    # Access credentials become a typed dct:RightsStatement node so that the
    # optional class constraint on dcat:Dataset/dcat:distribution is met.
    credentials = subject.get('credentials')
    if credentials and credentials not in ({'allow': [], 'deny': []}, {}):
        flat['credentials'] = dict(credentials, **{'@type': 'dct:RightsStatement'})

    # Services: access-style services become dcat:Distribution nodes
    # (dcat:accessURL), computational services become dcat:DataService nodes
    # (dcat:endpointURL). Non-DCAT technical fields are dropped.
    distributions, services = [], []
    for service in subject.get('services') or []:
        service = dict(service)
        service_type = str(service.pop('type', 'access')).lower()
        for noise in ('files', 'datatokenAddress', 'timeout', 'state',
                      'consumerParameters', 'compute', 'parameters', 'cost'):
            service.pop(noise, None)
        service.pop('credentials', None)
        if service_type == 'compute':
            service['type'] = 'Compute'
            services.append(service)
        else:
            service['type'] = 'Distribution'
            if isinstance(service.get('serviceEndpoint'), str):
                service['accessURL'] = service.pop('serviceEndpoint')
            distributions.append(service)
    if distributions:
        flat['distributions'] = distributions
    if services:
        flat['services'] = services

    return flat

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

def _label_of(node):
    """Best available human-readable name of a node (label/prefLabel/value)."""
    for key in ('rdfs:label', 'skos:prefLabel', 'http://www.w3.org/2000/01/rdf-schema#label',
                'http://www.w3.org/2004/02/skos/core#prefLabel'):
        value = node.get(key)
        if isinstance(value, list):
            value = value[0] if value else None
        if isinstance(value, dict):
            value = value.get('@value')
        if isinstance(value, str) and value:
            return value
    identifier = node.get('@id')
    if isinstance(identifier, str):
        return identifier.rstrip('/').rsplit('/', 1)[-1] or identifier
    return None

def _add_type(node, type_value):
    current = node.get('@type')
    if current is None:
        node['@type'] = type_value
    elif isinstance(current, list):
        if type_value not in current:
            current.append(type_value)
    elif current != type_value:
        node['@type'] = [current, type_value]

# Properties whose values must be instances of a specific class for the
# GeoDCAT-AP / DCAT-AP SHACL shapes (sh:class constraints). The official
# shape graphs used to rely on owl:imports of external ontologies (SPDX,
# IANA media types, EU linguistic systems) that declared such instances;
# instead the wrapper emits the typing triples itself so the output is
# self-describing and validates against unmodified shapes anywhere.
CLASS_CONSTRAINED_PROPERTIES = {
    'skos:inScheme': 'skos:ConceptScheme',
    'http://www.w3.org/2004/02/skos/core#inScheme': 'skos:ConceptScheme',
    'dct:language': 'dct:LinguisticSystem',
    'http://purl.org/dc/terms/language': 'dct:LinguisticSystem',
    'dct:format': 'dct:MediaTypeOrExtent',
    'http://purl.org/dc/terms/format': 'dct:MediaTypeOrExtent',
    'dcat:mediaType': 'dct:MediaType',
    'http://www.w3.org/ns/dcat#mediaType': 'dct:MediaType',
    'http://spdx.org/rdf/terms#checksum': 'http://spdx.org/rdf/terms#Checksum',
    'http://spdx.org/rdf/terms#algorithm': 'http://spdx.org/rdf/terms#ChecksumAlgorithm',
}

def type_constrained_nodes(obj):
    """Type resource nodes that SHACL class constraints require, and give
    skos:ConceptScheme nodes the mandatory dct:title (minCount 1)."""
    if isinstance(obj, dict):
        for key, value in obj.items():
            required_type = CLASS_CONSTRAINED_PROPERTIES.get(key)
            if required_type:
                items = value if isinstance(value, list) else [value]
                for item in items:
                    if isinstance(item, dict):
                        _add_type(item, required_type)
                        if required_type == 'skos:ConceptScheme' and \
                                'dct:title' not in item and \
                                'http://purl.org/dc/terms/title' not in item:
                            title = _label_of(item)
                            if title:
                                item['dct:title'] = title
            type_constrained_nodes(value)
    elif isinstance(obj, list):
        for item in obj:
            type_constrained_nodes(item)

def transform_author_to_agent(obj):
    if isinstance(obj, dict):
        if 'author' in obj and isinstance(obj['author'], str):
            obj['author'] = {
                "@type": "foaf:Agent",
                "foaf:name": obj['author']
            }
        if isinstance(obj.get('copyrightHolder'), str) and obj['copyrightHolder']:
            obj['copyrightHolder'] = {
                "@type": "foaf:Agent",
                "foaf:name": obj['copyrightHolder']
            }
        for k, v in obj.items():
            transform_author_to_agent(v)
    elif isinstance(obj, list):
        for item in obj:
            transform_author_to_agent(item)

def transform_service_endpoint_to_resource(obj):
    if isinstance(obj, dict):
        if 'serviceEndpoint' in obj and isinstance(obj['serviceEndpoint'], str):
            if 'dct:title' not in obj and 'name' not in obj:
                obj['dct:title'] = obj['serviceEndpoint']
            obj['serviceEndpoint'] = {
                "@id": obj['serviceEndpoint'],
                "@type": "rdfs:Resource"
            }
        if 'accessURL' in obj and isinstance(obj['accessURL'], str):
            obj['accessURL'] = {
                "@id": obj['accessURL'],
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

def propagate_hvd_to_service(obj, hvdCategory=None, applicableLegislation=None, creator=None, license=None):
    SERVICE_TYPES = {'dcat:DataService', 'https://www.w3.org/ns/dcat#DataService'}
    DISTRIBUTION_TYPES = {'dcat:Distribution', 'https://www.w3.org/ns/dcat#Distribution'}
    if isinstance(obj, dict):
        types = obj.get('@type')
        types = set(types) if isinstance(types, list) else {types}
        if types & SERVICE_TYPES:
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
                    "@type": ["foaf:Document", "rdfs:Resource"]
                }
        elif types & DISTRIBUTION_TYPES:
            # The DCAT-AP HVD shapes require applicableLegislation (and allow
            # hvdCategory/license) on distributions as well.
            if applicableLegislation:
                obj['r5r:applicableLegislation'] = applicableLegislation
            if hvdCategory:
                obj['r5r:hvdCategory'] = hvdCategory
            if license and 'dct:license' not in obj:
                obj['dct:license'] = license
            access_url = obj.get('dcat:accessURL')
            if isinstance(access_url, dict) and '@id' in access_url:
                obj['foaf:page'] = {
                    "@id": access_url['@id'],
                    "@type": ["foaf:Document", "rdfs:Resource"]
                }
        for k, v in obj.items():
            propagate_hvd_to_service(v, hvdCategory, applicableLegislation, creator, license)
    elif isinstance(obj, list):
        for item in obj:
            propagate_hvd_to_service(item, hvdCategory, applicableLegislation, creator, license)

@app.route('/api/aquarius/assets/ddo/<assed_did>', methods=['GET'])
def proxy(assed_did):
    try:
        log(INFO, f"Transforming DDO for DID: {assed_did}")
        response = requests.get(f"{TARGET_API_BASE}/{assed_did}")
        response.raise_for_status()
        ddo = response.json()
        if 'credentialSubject' in ddo:
            ddo = normalize_v5_ddo(ddo)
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
        license = compacted.get('dct:license')
        propagate_hvd_to_service(compacted, hvdCategory, applicableLegislation, creator, license)
        type_constrained_nodes(compacted)
        return jsonify(compacted), 200, {'Content-Type': 'application/ld+json'}
    except requests.exceptions.RequestException as e:
        return jsonify({
            "error": "Request failed",
            "details": str(e)
        }), getattr(e.response, 'status_code', 500)

if __name__ == '__main__':
    app.run(host="0.0.0.0", port=8000)
