CONO Kingdee offline sample analyzer
This is a partial deliverable. It does not collect data from Kingdee.
Requires Python 3.8 and an existing local samples JSON file.
Windows 7 runtime execution has not been tested.

1. Run install.bat to check the Python version.
2. Run run.bat samples.json.
3. Find JSON, CSV and an execution log in CONO_Kingdee_Sample_Reports.

Input format:
{
  "objects": {
    "dbo.POOrder": [{"FBrNo":"1","FInterID":"100"}],
    "dbo.POOrderEntry": [{"FBrNo":"1","FInterID":"100"}]
  }
}
Use only authorized, non-sensitive sample fields. The bundled example is synthetic.
Object and field names must match the task CSV exactly. Missing objects are
reported as missing. Null and empty key components are non-comparable. Zero components are
counted separately and still compared, since zero may be a valid value. A source row with multiple target matches is also counted
in the hit total. Values are compared as strings after parsing.
Matches describe only the supplied samples. They do not confirm business
relationships or full database coverage. No database connection is made.
