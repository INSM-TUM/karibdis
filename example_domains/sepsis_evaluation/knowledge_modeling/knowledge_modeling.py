import os
import sys

from rdflib import Graph
from pathlib import Path

karibdis_path = os.path.abspath('../../../src')
sys.path.insert(0, karibdis_path)

import extract_snomed_hierarchy
from karibdis.KnowledgeGraphBPMS import KnowledgeGraphBPMS
from karibdis.KnowledgeImporter import ExistingOntologyImporter, TextualImporter

# 1. Retrieve SNOMED hierarchy
extract_snomed_hierarchy.main()

# 2. Use KARIBDIS to load coverages from text
bpms = KnowledgeGraphBPMS()
ontology_importer = ExistingOntologyImporter(bpms.pkg)
snomed_hierarchy = Graph().parse('./snomed_hierarchy.ttl', format='turtle')
ontology_importer.accept_filtered_result(set(snomed_hierarchy), snomed_hierarchy)
ontology_importer.load()
coverage_importer = TextualImporter(bpms.pkg)
coverage_text = Path('./text_for_coverage_import.txt').read_text()
coverage_importer.import_content_from_statement(coverage_text)
coverage_importer.load()
bpms.pkg.changeset().serialize(destination='./antimicrobials_knowledge.ttl', format='turtle')
