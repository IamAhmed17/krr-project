import java.io.File;
import java.util.Arrays;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.HermiT.ReasonerFactory;

/** Run the installed HermiT reasoner without modifying any ontology. */
class HermitAudit {
    public static void main(String[] args) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology ontology = manager.loadOntologyFromOntologyDocument(new File(args[0]));
        var profile = new OWL2DLProfile().checkOntology(ontology);
        System.out.println("FILE: " + new File(args[0]).getName());
        System.out.println("OWL2_DL: " + profile.isInProfile());
        if (!profile.isInProfile()) {
            profile.getViolations().forEach(v -> System.out.println("PROFILE_VIOLATION: " + v));
            System.exit(3);
        }
        OWLReasoner reasoner = new ReasonerFactory().createReasoner(ontology);
        try {
            boolean consistent = reasoner.isConsistent();
            System.out.println("CONSISTENT: " + consistent);
            if (consistent) {
                var df = manager.getOWLDataFactory();
                var a = df.getOWLNamedIndividual(IRI.create("https://w3id.org/neurolead/test#AssayA"));
                var b = df.getOWLNamedIndividual(IRI.create("https://w3id.org/neurolead/test#AssayB"));
                if (ontology.containsIndividualInSignature(a.getIRI()))
                    System.out.println("ASSAYS_SAME_INFERRED: " + reasoner.isEntailed(df.getOWLSameIndividualAxiom(a, b)));
                var m = df.getOWLNamedIndividual(IRI.create("https://w3id.org/neurolead/resource/measurement/chembl/35255"));
                var pub = df.getOWLNamedIndividual(IRI.create("https://w3id.org/neurolead/resource/publication/CHEMBL1149106"));
                var support = df.getOWLObjectProperty(IRI.create("https://w3id.org/neurolead/schema#supportedByPublication"));
                if (ontology.containsIndividualInSignature(m.getIRI()))
                    System.out.println("PUBLICATION_CHAIN_ENTAILED: " + reasoner.isEntailed(df.getOWLObjectPropertyAssertionAxiom(support, m, pub)));
            }
        } finally { reasoner.dispose(); }
    }
}
