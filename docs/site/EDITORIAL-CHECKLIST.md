# Documentation editorial checklist

Use the public manual for tasks readers can accomplish. Keep implementation
notes, exact qualification results and contributor procedures in repository
references. Link to them where readers need those details.

- Start with the reader's goal. List prerequisites, steps, what to expect and
  how to recover. Explain the everyday workflow before optional automation.
- Verify Web labels, commands, version numbers, permissions and limits against
  the documented application source or existing evidence. Qualify any
  materially changed operating step before publishing it.
- Define terms at first use. Keep precise names, identifiers and warnings
  wherever they help readers install, troubleshoot or act safely.
- Keep credentials, device data and private media out of prose, examples,
  images and search. Give meaningful images useful alternative text and
  explain the relationship they show in adjacent prose.
- Preserve existing URLs and useful anchors. Check navigation, search,
  links, image references, and desktop and mobile layouts in both themes.
- Use the locked site tooling and build twice from the same committed source.
  Review the rendered README and full site. Record any release or deployment
  decision through the applicable owner approval process.

From the repository root, install the dependencies in an isolated Python
3.12 environment with `python -m pip install --require-hashes -r
docs/site/requirements.lock`. Run `python docs/site/build.py --output
/path/to/new-output` (the parent must exist). To preview search without an
external connection, serve the output over loopback with Python's
`http.server`.
