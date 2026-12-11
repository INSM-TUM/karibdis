def _activity_option(decision, activity):
    return next(filter(lambda op: op[0]['activity'] == activity, decision.options))

def eval_activity_option(decision, activity):
    return decision.evaluate_option(_activity_option(decision, activity))

def handle_activity_decision(engine, decision, activity):
    return engine.handle_decision(decision, _activity_option(decision, activity))

def decide_next_activity(engine, activity):
    decision = next(engine.open_decisions())
    handle_activity_decision(engine, decision, activity)