# Final Deliverables Checklist

Tick each item when it is really finished.

## 1. Source code and database
- [ ] Project folder runs on a clean computer: `python main.py` opens the login screen
- [ ] `library.db` is included (remove the `library.db` line from `.gitignore` first)
- [ ] All four core features work: books, members, borrowing and returns, overdue tracking
- [ ] Search, filtering and at least two reports work
- [ ] Every screen tried by hand with both accounts (admin and librarian) in the real window
- [ ] Automated tests pass: `python -m unittest discover -s tests`
- [ ] Every member can explain his own files (see `internal/STUDY_GUIDE_AR.md`)

## 2. Entity Relationship Diagram
- [x] `ERD/ERD.png` generated from the real database (tables, PK, FK, relationships)

## 3. Project documentation (PDF or Word)
- [x] `Project_Documentation.pdf` added (title, team names, section, description, database, roles, accounts, AI usage)
- [ ] ERD image inserted in section 5.1 (replace the placeholder sentence)
- [ ] AI usage table in section 9 filled by every member
- [ ] Edu ID: confirm with the instructor whether it is required (the course specification lists it)
- [ ] Features described in the document match what was actually built
- [ ] PDF exported again after the last edit

## 4. Demo video (2 to 3 minutes)
- [ ] Shows the application running and a short tour of the interface

## Also
- [ ] `AI_usage.md` filled by every member
- [ ] README team table and development status updated
