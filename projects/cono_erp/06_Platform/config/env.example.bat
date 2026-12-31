REM Copy this file to config\env.bat and fill in the real values.
REM config\env.bat holds passwords: never commit it, never push it to another machine.
REM Loaded by tools\start_api.bat, tools\start_sync.bat and tools\fix_lan.bat.
REM
REM Quoted form below handles most special characters. Avoid % and " in values,
REM and keep the keys (API_KEY / ADMIN_KEY) plain ASCII letters and digits.

REM Kingdee read-only account password, from the DBA.
REM Only needed by the sync scheduler; the API starts without it.
set "CONO_ERP_SOURCE_PASSWORD=CHANGE_ME_kingdee_reader_password"

REM Password of our own platform DB account (cono_erp_app), chosen by us.
set "CONO_ERP_TARGET_PASSWORD=CHANGE_ME_platform_db_password"

REM Random strings we invent. The website sends API_KEY; humans log in with ADMIN_KEY.
set "CONO_ERP_API_KEY=CHANGE_ME_random_ascii_32_chars"
set "CONO_ERP_ADMIN_KEY=CHANGE_ME_another_random_ascii_32_chars"
