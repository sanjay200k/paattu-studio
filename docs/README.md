# paattu-studio docs

Start with [00_START_HERE.md](00_START_HERE.md). The files `00` to `11` are the source of the documentation.

**The complete guide in one file:** [paattu-studio-guide.pdf](paattu-studio-guide.pdf) has every doc from 00 to 11 in order, a cover page, a clickable table of contents with page numbers, the diagrams, and Appendix A with the `--help` of every command. [paattu-studio-guide.html](paattu-studio-guide.html) is the same guide as one web page. Don't edit these two files by hand. After you change a Markdown file, rebuild them from the project folder (about 15 seconds, needs Microsoft Edge or Chrome):

```powershell
python scripts\build_docs_pdf.py
```
