# Lexical queries and excerpts

`lexical.parse(raw)` returns a `Query`. The index chooses the analyzer when it evaluates that query. The parser preserves spelling and joins bare clauses with spaces.

| Input | Meaning |
| --- | --- |
| `blue green` | At least one bare term must match. |
| `ALL blue green` | Every bare term must match. Only a leading, unquoted uppercase `ALL` switches the mode. |
| `blue "green tea" -iced` | Require `blue` and the contiguous phrase in one field. Exclude documents containing `iced`. |
| `"red fox" "old oak"` | Require both phrases. Each phrase must stay within a field. |

Separate clauses with ASCII whitespace. Each unquoted clause can yield several analyzed terms. For example, `-red-blue` excludes either word. Quoted phrases are stored in `Query.phrases`, separately from `Query.text`. Quotation marks must enclose a complete clause. The grammar has no escape syntax, negative phrases or Boolean grouping. Use the typed query directly to supply literal strings. At least one positive clause is required. The parser rejects empty clauses, standalone negative signs and unbalanced quotes with `Error.Invalid`. It returns `Error.TooLarge` above 65,536 input bytes or 1,024 clauses. An operator does not count toward the clause limit.

## Analyzer behavior

- `.Legacy` matches the existing VeinDB tokenizer. ASCII letters fold to lowercase. ASCII letters, digits, underscores and every non-ASCII byte belong to words. An em dash can therefore join two words.
- `.Unicode` uses Blood's `std.text.is_alphanumeric` and underscores to form runs. Unicode marks can continue a word. It applies `std.text.fold_char` to each scalar. Punctuation such as an em dash separates words. Consecutive ideographs form a single run. This mode does no stemming, accent stripping, canonical normalization, multi-character case expansion or dictionary-based segmentation.

`tokenize` returns the terms in source order, preserving duplicates and half-open byte ranges in the original UTF-8 input. Treat a change in analyzer or Unicode data version as a reason to rebuild derived indexes.

## Snippets

Pass normalized terms to `snippet`. The excerpt centers on the first complete matching token that fits `max_bytes`. Its text retains the original casing and contains no markup. The byte budget applies to that text alone. A window edge can cut through a neighboring word but always falls on a UTF-8 scalar boundary. With no fitting hit, the result has empty text and no matches.

`Snippet.start` is the byte offset in the original field. Every match is a complete token with a half-open range relative to the excerpt. Add `Snippet.start` to both ends to recover the source offsets. For example, `K` folds to `k` in Unicode mode, but its source span still occupies three bytes. Escape the original text for the rendering context before adding any markup.
