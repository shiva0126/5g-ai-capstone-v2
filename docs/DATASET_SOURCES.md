# Dataset Sources Matching Proposal Scope

## Primary (directly aligned to 5G attacks)
1. DLTeamTUC/5GDatasets (GitHub)
   - Flooding, replay, fuzzing, PFCP deletion DoS, benign labels.
   - URL: https://github.com/DLTeamTUC/5GDatasets

2. 5GC PFCP Intrusion Detection Dataset (Zenodo)
   - PFCP Establishment/Deletion/Modification DoS scenarios.
   - URL: https://zenodo.org/records/7888347

3. NCSRD-DS-5GDDoS (Zenodo)
   - Real 5G radio/core metrics with sporadic DDoS.
   - URL: https://zenodo.org/records/13900057

## Optional (proposal-adjacent)
4. Netslab-5GORAN-IDD (Kaggle/DOI)
   - Open RAN IDS with DoS/DDoS + benign.
   - URL: https://www.kaggle.com/datasets/netslabdemo/netslab-5g-oran-idd
   - DOI: https://doi.org/10.34740/kaggle/ds/7416931

5. 5G CVE Dataset (Zenodo)
   - Text classification for vulnerability triage (not traffic IDS).
   - URL: https://zenodo.org/records/16736495

## Notes
- Start model training with traffic/tabular datasets (1,2,3).
- Keep (5) as a separate NLP task, not mixed with traffic classifier.
