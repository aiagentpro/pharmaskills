# Define-XML 2.1 notes with citations

Written for this project; summarises public guidance, no specification text is copied.

- Define-XML v2.1 (CDISC), document structure chapter (verify the chapter number in your copy): define.xml is an ODM 1.3.2 document whose
  MetaDataVersion holds ItemGroupDef (datasets), ItemDef (variables), CodeList, MethodDef and
  CommentDef elements, with the `def:` namespace for the define extensions.
  https://www.cdisc.org/standards/data-exchange/define-xml
- Define-XML v2.1, dataset and variable metadata chapter: every ItemGroupDef lists ItemRef entries in order with
  OrderNumber, Mandatory and KeySequence; ItemDef carries DataType and Length; CodeListRef links
  a variable to a CodeList whose items are the coded values.
- FDA Study Data Technical Conformance Guide, section on Define-XML: define.xml accompanies
  each submitted study's datasets; the file name is `define.xml` in the study folder of
  eCTD Module 5. https://www.fda.gov/industry/fda-resources-for-data-standards/study-data-standards-resources
- SDTMIG v3.4, introduction on submission metadata: dataset and variable metadata in the
  define must match the datasets submitted.
- ICH M4 Module 5: study data and define.xml are located under the study's Module 5 folder.

What the native structural pass checks and what it does not: see `validation-rules.md`.
The official XSD is distributed by CDISC with licence terms that do not allow vendoring it
here; supply it with `--xsd` to add the schema pass.
