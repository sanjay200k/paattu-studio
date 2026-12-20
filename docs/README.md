# paattu-studio docs

**New here? Read these three first:**

1. [big_picture.md](big_picture.md): how the whole program works, in plain words.
2. [recipes.md](recipes.md): copy-paste steps for every daily job.
3. [beginner_mistakes.md](beginner_mistakes.md): what you see, why, and the fix.

Then go to [00_START_HERE.md](00_START_HERE.md). These three files, `00` to `11`, and `cheat_sheet.md` are the source of the documentation.

**The complete guide in one file:** [paattu-studio-guide.pdf](paattu-studio-guide.pdf) has a cover (with the date and git commit it was built from), a one-page cheat sheet, a clickable table of contents with page numbers, the three beginner chapters, every doc from 00 to 11 in order, the diagrams, Appendix A with the `--help` of every command, and an index of key terms. [paattu-studio-guide.html](paattu-studio-guide.html) is the same guide as one web page, with a sidebar and a search box. It works offline.

Don't edit these two files by hand. After you change a Markdown file, rebuild them from the project folder (needs Microsoft Edge or Chrome):

```powershell
python scripts\build_docs_pdf.py
```

The build first runs `python -m pytest` (a few minutes) and puts the real test count into the guide. It stops if a test fails, a link is broken, a diagram would print too small, or something looks like an API key. Add `--no-tests` for a quick draft.
