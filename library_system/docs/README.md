# Project Documents

Everything the course asks us to submit, besides the source code, lives in this folder.

| Deliverable | File | Status |
|---|---|---|
| 2. Entity Relationship Diagram | [`ERD/ERD.png`](ERD/ERD.png) (source: [`ERD/erd.dbml`](ERD/erd.dbml)) | Done |
| 3. Project documentation (PDF) | [`Project_Documentation.pdf`](Project_Documentation.pdf) | Needs the ERD image and the AI table filled, then re-export |
| 3. AI tools usage log | [`AI_usage.md`](AI_usage.md) | Each member fills his row |
| 4. Demo video (2-3 minutes) | Not stored in the repository; submit it separately | To do |

Submission checklist: [`Deliverables_Checklist.md`](Deliverables_Checklist.md)

## Folder layout

```
docs/
├── README.md                    # this index
├── Project_Documentation.pdf    # final documentation (PDF)
├── AI_usage.md                  # AI tools usage log
├── Deliverables_Checklist.md    # what to submit and what is still missing
├── ERD/
│   ├── ERD.png                  # diagram generated from the real database
│   └── erd.dbml                 # editable source (paste into dbdiagram.io)
└── internal/
    ├── TEAM_GUIDE_AR.md         # internal team guide in Arabic (not for submission)
    └── STUDY_GUIDE_AR.md        # who explains what + practice questions (not for submission)
```

## Notes

- If the database schema changes, update `ERD/erd.dbml`, regenerate the diagram on [dbdiagram.io](https://dbdiagram.io) and replace `ERD/ERD.png`.
- Re-export `Project_Documentation.pdf` after every edit of the documentation.
