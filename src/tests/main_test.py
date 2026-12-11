import unittest
import datetime
import itertools
from contextlib import contextmanager
# from . import context
from karibdis.ProcessKnowledgeGraph import ProcessKnowledgeGraph
from karibdis.KGProcessEngine import KGProcessEngine
from rdflib import Graph, URIRef, RDF, Literal, Namespace
import importlib.resources
from karibdis.utils import BASE_PROCESS_ONTOLOGY as BPO, BASE_URL
from .test_utils import eval_activity_option, handle_activity_decision

_nsp = Namespace(str(BPO))
DECLARE = Namespace(str(BASE_URL) + 'declare/')

from pyshacl import validate



class TestDefaultDeductions(unittest.TestCase):

    @contextmanager
    def get_deduction_additions(self, graph): # Allows checking inclusion with triple patterns instead of full triples
        before = set(graph)
        new = Graph()
        try:
            yield new
        finally:
            after = set(graph)
            new_set = after - before
            new += new_set


    def testStaleCaseRequiresDecision(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        test_graph.parse(importlib.resources.files('tests').joinpath('running_case_example.ttl'), format='turtle')

        engine.deduce() 

        created_decision = next(engine.open_decisions(), None)
        self.assertIsNotNone(created_decision)
        self.assertEqual(created_decision.decision_type, _nsp.OpenTasksDecision)
        self.assertEqual(created_decision.bindings.get('case', None), URIRef('http://example.org/Case_B'))


    def testClosedCaseDoesNotRequiresDecision(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        test_graph.parse(importlib.resources.files('tests').joinpath('running_case_example.ttl'), format='turtle')
        test_graph.add((URIRef('http://example.org/Case_B'), BPO.closedAt, Literal(datetime.datetime.now())))
        
        engine.deduce() 

        created_decision = next(engine.open_decisions(), None)
        self.assertIsNone(created_decision)


    def testDeclareInit(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        test_graph.parse(importlib.resources.files('tests').joinpath('running_case_example.ttl'), format='turtle')
        activity = URIRef('http://example.org/Activity_ER%20Registration')
        test_graph.add((activity, DECLARE.init, activity))

        with self.get_deduction_additions(test_graph) as new:
            engine.open_new_case()
        self.assertIn((None, BPO.instanceOf, activity), new)

        
    def testDeclareChoice(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        
        activity1 = URIRef('http://example.org/Activity_A')
        activity2 = URIRef('http://example.org/Activity_B')
        any_activity = URIRef('http://example.org/Activity_Any')
        test_graph.add((activity1, RDF.type, BPO.Activity))
        test_graph.add((activity2, RDF.type, BPO.Activity))
        test_graph.add((any_activity, RDF.type, BPO.Activity))
        test_graph.add((activity1, DECLARE.choice, activity2))
        
        engine.open_new_case()
        engine.deduce()
        
        decision = next(engine.open_decisions())
        # Constrained activities are equally rewarded over other activities
        self.assertEqual(eval_activity_option(decision, activity1)[0], eval_activity_option(decision, activity2)[0])
        self.assertGreater(eval_activity_option(decision, activity1)[0], eval_activity_option(decision, any_activity)[0])
        
        handle_activity_decision(engine, decision, activity1)
        engine.complete_task(next(engine.open_tasks())[0])
        decision = next(engine.open_decisions())
        self.assertEqual(eval_activity_option(decision, activity1)[0], eval_activity_option(decision, any_activity)[0])
        self.assertEqual(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, any_activity)[0])


    def testDeclareRespondedExistence(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)

        activity1 = URIRef('http://example.org/Activity_A')
        activity2 = URIRef('http://example.org/Activity_B')
        test_graph.add((activity1, RDF.type, BPO.Activity))
        test_graph.add((activity2, RDF.type, BPO.Activity))
        test_graph.add((activity1, DECLARE.responded_existence, activity2))

        engine.open_new_case()
        engine.deduce()
        # Constraint not triggered yet; activity2 not rewarded
        decision = next(engine.open_decisions())
        self.assertEqual(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity1)
        engine.complete_task(next(engine.open_tasks())[0])

        decision = next(engine.open_decisions())
        # Constraint triggered; activity2 rewarded
        self.assertGreater(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity2)
        engine.complete_task(next(engine.open_tasks())[0])


    def testDeclareResponse(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)

        activity1 = URIRef('http://example.org/Activity_A')
        activity2 = URIRef('http://example.org/Activity_B')
        test_graph.add((activity1, RDF.type, BPO.Activity))
        test_graph.add((activity2, RDF.type, BPO.Activity))
        test_graph.add((activity1, DECLARE.response, activity2))

        engine.open_new_case()
        engine.deduce()
        # Constraint not triggered yet; activity2 not rewarded
        decision = next(engine.open_decisions())
        self.assertEqual(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity1)
        engine.complete_task(next(engine.open_tasks())[0])
        
        decision = next(engine.open_decisions())
        # Edge case: activity2 triggers first 
        self.assertGreater(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity1)
        engine.complete_task(next(engine.open_tasks())[0])

        
        decision = next(engine.open_decisions())
        # Constraint triggered; activity2 rewarded
        self.assertGreater(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity2)
        engine.complete_task(next(engine.open_tasks())[0])

        
    def testDeclareResponseAlt(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        
        activity1 = URIRef('http://example.org/Activity_A')
        activity2 = URIRef('http://example.org/Activity_B')
        test_graph.add((activity1, RDF.type, BPO.Activity))
        test_graph.add((activity2, RDF.type, BPO.Activity))
        test_graph.add((activity1, DECLARE.response, activity2))

        engine.open_new_case()
        engine.deduce()
        # Constraint not triggered yet; activity2 not rewarded
        decision = next(engine.open_decisions())
        self.assertEqual(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity1)
        engine.complete_task(next(engine.open_tasks())[0])

        decision = next(engine.open_decisions())
        # Edge case: activity1 triggers twice 
        # Constraint triggered; activity2 not rewarded
        self.assertGreater(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity1)
        engine.complete_task(next(engine.open_tasks())[0])
        
        decision = next(engine.open_decisions())
        # Constraint still triggered; activity2 rewarded
        self.assertGreater(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity2)
        engine.complete_task(next(engine.open_tasks())[0])
        
        decision = next(engine.open_decisions())
        # Constraint fulfilled for all instances; activity2 no longer rewarded
        self.assertEqual(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        
        
    def testDeclareNotRespondedExistence(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)

        activity1 = URIRef('http://example.org/Activity_A')
        activity2 = URIRef('http://example.org/Activity_B')
        any_activity = URIRef('http://example.org/Activity_Any')
        test_graph.add((activity1, RDF.type, BPO.Activity))
        test_graph.add((activity2, RDF.type, BPO.Activity))
        test_graph.add((any_activity, RDF.type, BPO.Activity))
        test_graph.add((activity1, DECLARE.not_responded_existence, activity2))

        for selected, not_selected in itertools.permutations([activity1, activity2]):
            case = engine.open_new_case()
            engine.deduce()
            # Constraint not triggered yet; not selected activity not penalised
            decision = next(engine.open_decisions())
            self.assertEqual(eval_activity_option(decision, not_selected)[0], eval_activity_option(decision, selected)[0])
            handle_activity_decision(engine, decision, selected)
            engine.complete_task(next(engine.open_tasks())[0])
            
            decision = next(engine.open_decisions())
            # Constraint triggered; not selected activity penalised
            self.assertLess(eval_activity_option(decision, not_selected)[0], eval_activity_option(decision, selected)[0])
            self.assertLess(eval_activity_option(decision, not_selected)[0], eval_activity_option(decision, any_activity)[0])
            handle_activity_decision(engine, decision, selected)
            engine.complete_task(next(engine.open_tasks())[0])
            engine.close_case(case)
        
        
    def testDeclarePrecedence(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)

        activity1 = URIRef('http://example.org/Activity_A')
        activity2 = URIRef('http://example.org/Activity_B')
        any_activity = URIRef('http://example.org/Activity_Any')
        test_graph.add((activity1, RDF.type, BPO.Activity))
        test_graph.add((activity2, RDF.type, BPO.Activity))
        test_graph.add((any_activity, RDF.type, BPO.Activity))
        test_graph.add((activity1, DECLARE.precedence, activity2))

        engine.open_new_case()
        engine.deduce()
        
        decision = next(engine.open_decisions())
        # Precedence constraint not fulfilled; activity2 is penalised
        self.assertEqual(eval_activity_option(decision, activity1)[0], eval_activity_option(decision, any_activity)[0])
        self.assertLess(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, activity1)[0])
        handle_activity_decision(engine, decision, activity1)
        engine.complete_task(next(engine.open_tasks())[0])
        
        # Precedence constraint fulfilled; activity2 no longer penalised
        decision = next(engine.open_decisions())
        self.assertEqual(eval_activity_option(decision, activity2)[0], eval_activity_option(decision, any_activity)[0])
        
        handle_activity_decision(engine, decision, activity2)
        engine.complete_task(next(engine.open_tasks())[0])
        
    
    def testDeclareChainResponse(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        activity = URIRef('http://example.org/Activity_A')
        test_graph.add((activity, RDF.type, BPO.Activity))
        test_graph.add((activity, DECLARE.init, activity))
        activity2 = URIRef('http://example.org/Activity_B')
        test_graph.add((activity2, RDF.type, BPO.Activity))
        test_graph.add((activity, DECLARE.chainresponse, activity2))
        activity3 = URIRef('http://example.org/Activity_C')
        test_graph.add((activity3, RDF.type, BPO.Activity))
        test_graph.add((activity2, DECLARE.chainresponse, activity3))

        engine.open_new_case()
        with self.get_deduction_additions(test_graph) as new:
            engine.complete_task(next(engine.open_tasks())[0])
        self.assertIn((None, BPO.instanceOf, activity2), new)

        with self.get_deduction_additions(test_graph) as new:
            engine.complete_task(next(engine.open_tasks())[0])
        self.assertIn((None, BPO.instanceOf, activity3), new)


    def testDeclareExactlyOnce(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        once_activity = URIRef('http://example.org/Activity_Once')
        test_graph.add((once_activity, RDF.type, BPO.Activity))
        test_graph.add((once_activity, DECLARE.exactly_one, once_activity))
        also_once_activity = URIRef('http://example.org/Activity_Also_Once')
        test_graph.add((also_once_activity, RDF.type, BPO.Activity))
        test_graph.add((also_once_activity, DECLARE.exactly_one, also_once_activity))
        any_activity = URIRef('http://example.org/Activity_Any')
        test_graph.add((any_activity, RDF.type, BPO.Activity))
        engine.open_new_case()

        decision = next(engine.open_decisions())
        # Activities still have to be executed
        self.assertGreater(eval_activity_option(decision, once_activity)[0], eval_activity_option(decision, any_activity)[0])
        self.assertGreater(eval_activity_option(decision, also_once_activity)[0], eval_activity_option(decision, any_activity)[0])

        handle_activity_decision(engine, decision, once_activity)
        engine.complete_task(next(engine.open_tasks())[0])
        decision = next(engine.open_decisions())
        # One activity has been executed already
        self.assertGreater(eval_activity_option(decision, any_activity)[0], eval_activity_option(decision, once_activity)[0])
        self.assertGreater(eval_activity_option(decision, also_once_activity)[0], eval_activity_option(decision, any_activity)[0])


    def testLastCompleted(self):
        test_graph = ProcessKnowledgeGraph()
        engine = KGProcessEngine(test_graph)
        activity = URIRef('http://example.org/Activity_A')
        test_graph.add((activity, RDF.type, BPO.Activity))

        case = engine.open_new_case()
        engine.deduce() # Creates new task
        handle_activity_decision(engine, next(engine.open_decisions()), activity)
        engine.complete_task(next(engine.open_tasks())[0])
        engine.deduce() # Creates new task
        handle_activity_decision(engine, next(engine.open_decisions()), activity)
        second_task = next(engine.open_tasks())[0]
        engine.complete_task(second_task)


        testURI = URIRef('http://example.org/lastCompleted')
        assertion_graph = Graph().parse(data='''
            @prefix : <http://infs.cit.tum.de/karibdis/baseontology/> .
            @prefix ex: <http://infs.cit.tum.de/karibdis/tests/> .
            @prefix sh: <http://www.w3.org/ns/shacl#> .
            @prefix rules: <http://infs.cit.tum.de/karibdis/rules/> .
                                        
            ex:TestLastCompleted a sh:NodeShape ;
                sh:targetClass :Case ;
                sh:rule [
                    a sh:SPARQLRule ;
                    sh:construct """
                        CONSTRUCT {
                            ?task <'''+str(testURI)+'''> $this .
                        } WHERE {
                            BIND (rules:lastCompleted($this) AS ?task) .
                        }
                    """ ;
                ] .
        ''', format='ttl')
        test_graph += assertion_graph
        engine.deduce()
        self.assertIn((second_task, testURI, case), test_graph)
        

        


if __name__ == '__main__':
    unittest.main()