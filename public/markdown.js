// Minimal, safe Markdown renderer for model output (security defect S3).
//
// Model output is untrusted: a prompt-injected reply can contain HTML or
// script. This renderer never parses HTML. It builds DOM nodes and sets text
// only through textContent, so any "<script>" in the output is shown as text.
// Supported: headings, paragraphs, bullet and numbered lists, fenced code
// blocks, **bold**, *italic* and `code`. Links are deliberately rendered as
// plain text.
"use strict";

(function (global) {
  const INLINE = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/;

  function appendInline(parent, text) {
    for (const part of text.split(INLINE)) {
      if (!part) continue;
      let node;
      if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
        node = document.createElement("strong");
        node.textContent = part.slice(2, -2);
      } else if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
        node = document.createElement("code");
        node.textContent = part.slice(1, -1);
      } else if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
        node = document.createElement("em");
        node.textContent = part.slice(1, -1);
      } else {
        node = document.createTextNode(part);
      }
      parent.appendChild(node);
    }
  }

  function renderMarkdown(source, container) {
    container.replaceChildren();
    const lines = String(source).replace(/\r\n?/g, "\n").split("\n");
    let list = null;
    let paragraph = null;
    let i = 0;

    const closeBlocks = () => { list = null; paragraph = null; };

    while (i < lines.length) {
      const line = lines[i];

      if (line.trim().startsWith("```")) {
        closeBlocks();
        const pre = document.createElement("pre");
        const code = document.createElement("code");
        const body = [];
        i += 1;
        while (i < lines.length && !lines[i].trim().startsWith("```")) body.push(lines[i++]);
        code.textContent = body.join("\n");
        pre.appendChild(code);
        container.appendChild(pre);
        i += 1;
        continue;
      }

      const heading = /^(#{1,6})\s+(.*)$/.exec(line);
      const bullet = /^\s*[-*+]\s+(.*)$/.exec(line);
      const numbered = /^\s*\d+[.)]\s+(.*)$/.exec(line);

      if (heading) {
        closeBlocks();
        const h = document.createElement("h" + Math.min(heading[1].length + 2, 6));
        appendInline(h, heading[2]);
        container.appendChild(h);
      } else if (bullet || numbered) {
        const tag = bullet ? "ul" : "ol";
        if (!list || list.tagName.toLowerCase() !== tag) {
          paragraph = null;
          list = document.createElement(tag);
          container.appendChild(list);
        }
        const li = document.createElement("li");
        appendInline(li, (bullet || numbered)[1]);
        list.appendChild(li);
      } else if (line.trim() === "") {
        closeBlocks();
      } else {
        list = null;
        if (!paragraph) {
          paragraph = document.createElement("p");
          container.appendChild(paragraph);
        } else {
          paragraph.appendChild(document.createElement("br"));
        }
        appendInline(paragraph, line);
      }
      i += 1;
    }
  }

  global.renderMarkdown = renderMarkdown;
})(window);
