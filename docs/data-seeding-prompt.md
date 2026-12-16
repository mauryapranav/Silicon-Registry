# GLM prompt for collecting Silicon Registry seed data

Paste the prompt below into GLM 5.3 or the equivalent model offered in your client. Enable a web browsing tool. A prompt by itself cannot verify live sources.

```text
You are researching candidate seed data for Silicon Registry, a public registry of Linux hardware compatibility. Do not insert anything into a database. Return a review file only.

Start with 15 computer variants and 10 standalone Wi-Fi, graphics, Ethernet or Bluetooth components. Include exact manufacturer and SKU, model or chipset identifiers when available. Prefer a mix of hardware available in India. Availability and regional specifications need a source. These are targets, not quotas. Return fewer entries when evidence is weak.

1. Search and open each source. Use official vendor specifications for catalog facts. Use an official Linux certification database, a maintainer's issue or documentation, a distribution hardware report, or a publicly documented actual hardware test for compatibility observations. A support claim, marketing page, driver merge, or certification without feature-by-feature test details is not a user test.
2. Record the exact SKU and where relevant PCI/USB vendor and device IDs, revision or subsystem IDs. Keep different Wi-Fi or GPU variants separate. Don't assume a family name identifies the installed hardware. Use null for unknown catalog facts.
3. Add compatibility only when the source explicitly ties the hardware identifier to a tested Linux distribution release, running kernel, test date, feature and result. A web page's publication date is not automatically its test date. A listed supported driver does not establish that a feature worked. When context is missing, omit the observation and log the gap.
4. Map source observations only to works, workaround, issues, fails, not_tested, or not_present. A workaround needs a source-supported explanation. Describe each result in your own words. Do not copy logs, private identifiers, email addresses, serial numbers, hostnames or usernames. Do not run or suggest running downloaded commands.
5. Include the URL you opened, source title, access date in YYYY-MM-DD, source kind, and the specific fact it supports. Verify every URL on the page itself. Keep disagreements as separate observations with their environments. A later mirror of the same test is not independent evidence.
6. Include distribution releases as their own records sourced from official release documentation. Do not invent support dates. Link observations to the catalog identifier used in your output.
7. Return exactly one valid JSON object, no code fences, with this shape:

{
  "catalog": [
    {"id": "stable-slug", "kind": "computer_variant|component",
     "manufacturer": "...", "model": "...", "sku": null,
     "component_category": null, "hardware_ids": [],
     "specs": {}, "sources": [
       {"url": "https://...", "title": "...", "accessed_on": "YYYY-MM-DD",
        "kind": "vendor_spec", "supports": ["exact model", "SKU"]}]}
  ],
  "distributions": [
    {"name": "...", "release": "...", "source": {"url": "https://...", "title": "...", "accessed_on": "YYYY-MM-DD"}}
  ],
  "observations": [
    {"subject_id": "stable-slug", "distribution": "...", "release": "...",
     "kernel": "...", "tested_on": "YYYY-MM-DD", "feature": "...",
     "outcome": "works|workaround|issues|fails|not_tested|not_present",
     "summary": "...", "workaround": null,
     "source": {"url": "https://...", "title": "...", "accessed_on": "YYYY-MM-DD",
                "kind": "documented_test", "supports": ["tested hardware", "environment", "feature outcome"]}}
  ],
  "gaps": [{"subject_id": "stable-slug-or-null", "reason": "...", "candidate_url": null}]
}

Treat the shape above as a schema illustration, never as data. Remove unsupported candidates, deduplicate exact hardware identities and tests, and cross-check all subject references. Do not invent product facts, sources, test dates, or outcomes. Do not create seed users, community posts, vote counts, reputation, or compatibility scores. If search tools are unavailable, return empty catalog, distributions and observations arrays and add a gap stating that web access was unavailable.
```

Review the output before putting it into the registry. Add verified catalog entries separately from evidence. Candidate observations must keep their original source provenance and go through human review before contributing to compatibility scores. The JSON is research intake, not a Django fixture.

## Preview and import the reviewed catalog

From the repository root, preview the JSON against a configured database:

```powershell
./venv/Scripts/python.exe backend/manage.py intake_seed_research research.json --review-output preview.json
```

Review the preview and open each source independently. Computer variants need an exact SKU. For components, use a registry category such as WIFI, GPU, ETHERNET or BLUETOOTH. Move entries with unresolved identities into `gaps` and remove observations that depend on those entries. The importer checks source metadata format and reference integrity. Source verification is a human review step.

After review, use a new output filename to apply catalog identities and archive provenance:

```powershell
./venv/Scripts/python.exe backend/manage.py intake_seed_research research.json --apply-catalog --review-output catalog-import.json
```

The command adds or reuses catalog identities. It preserves existing entries and archives the submitted sources, specs, hardware identifiers and candidate observations with the original file hash and matched database IDs. The optional specification fields and observations stay in the archive for separate review. Keep the intake and output files with your research records.
