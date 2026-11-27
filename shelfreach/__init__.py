"""ShelfReach - FMCG retail-distribution analytics.

Modules (in pipeline order):
    data_download  -> fetch the real UCI Online Retail II file (raw, gitignored)
    sample         -> cut a small, committed sample of the real sales
    synth          -> SYNTHETIC distribution layer (territories, outlets, reps, beats, visits)
    config         -> load + validate the YAML "account setup"
    load           -> data-quality checks, quarantine, star-schema load
    kpis           -> run the portable SQL KPI files
    routing        -> OR-Tools beat-route optimisation
    pipeline       -> runs everything and writes metrics.json
"""
