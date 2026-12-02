### Experimental Evaluation of Correctness and Output-Completeness

This folder contains the source files to reproduce the experiments described in the article *Knowledge Graphs as Key Technology for Semantically Explainable Business Process Execution Support* (currently unpublished). 

It is structured as follows:
- **[IS_SEPSIS_EVAL.ipynb](IS_SEPSIS_EVAL.ipynb) defines the experiments and runs them for the Karibdis prototype.**
- [util/](util/) contains utility code for running experiments
- [knowledge_modeling/](knowledge_modeling/) contains all code necessary to build the antimicrobial background knowledge set used by the Karibdis prototype in the experiments.
- [additional_knowledge.ttl](additional_knowledge.ttl) contains the remaining, handcrafted rules used used by the Karibdis prototype in the experiments