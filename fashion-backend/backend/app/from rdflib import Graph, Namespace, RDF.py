from rdflib import Graph, Namespace, RDF, RDFS, OWL, URIRef

# Create a graph
g = Graph()

# Define the base namespace
EX = Namespace("http://example.org/physics#")
g.bind("ex", EX)
g.bind("owl", OWL)
g.bind("rdfs", RDFS)

# Create the ontology
ontology = URIRef("http://example.org/physics")
g.add((ontology, RDF.type, OWL.Ontology))

# List of physics topics (classes)
topics = [
    "GravityAndWeight",
    "SpeedDistanceTime",
    "ForcesAndFriction",
    "SimpleMachines",
    "LightAndShadows",
    "HeatTransfer",
    "Magnetism",
    "ElectricityBasics"
]

# Add each topic as an OWL class
for topic in topics:
    g.add((EX[topic], RDF.type, OWL.Class))
    g.add((EX[topic], RDFS.label, EX[topic]))

# Save the OWL file
output_path = "/mnt/data/physics-topics.owl"
g.serialize(destination=output_path, format="xml")

output_path
