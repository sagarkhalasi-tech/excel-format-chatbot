# SchemaCheck eval report

Cases: 31

## Summary by format

| Format | Cases | Detection | Fix | JSON | Overall |
|---|---:|---:|---:|---:|---:|
| correct_file | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| wrong_header_names | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| shuffled_column_order | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| missing_required_column | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| extra_columns | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| mixed_date_formats | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| numbers_as_text_currency | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| blank_and_duplicate_rows | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| multi_sheet_wrong_sheet | 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| title_row_and_csv | 4 | 1.00 | 1.00 | 1.00 | 1.00 |

**Overall score:** 100.00%

## Case detail

| Format | Case | Detection | Fix | JSON | Overall |
|---|---|---:|---:|---:|---:|
| correct_file | correct_basic | 1.00 | 1.00 | 1.00 | 1.00 |
| correct_file | correct_single_row | 1.00 | 1.00 | 1.00 | 1.00 |
| correct_file | correct_finance_dept | 1.00 | 1.00 | 1.00 | 1.00 |
| wrong_header_names | aliases_common | 1.00 | 1.00 | 1.00 | 1.00 |
| wrong_header_names | aliases_mixed_case | 1.00 | 1.00 | 1.00 | 1.00 |
| wrong_header_names | aliases_spaced | 1.00 | 1.00 | 1.00 | 1.00 |
| shuffled_column_order | reverse_order | 1.00 | 1.00 | 1.00 | 1.00 |
| shuffled_column_order | middle_swap | 1.00 | 1.00 | 1.00 | 1.00 |
| shuffled_column_order | rotated_left | 1.00 | 1.00 | 1.00 | 1.00 |
| missing_required_column | missing_salary | 1.00 | 1.00 | 1.00 | 1.00 |
| missing_required_column | missing_email | 1.00 | 1.00 | 1.00 | 1.00 |
| missing_required_column | missing_employee_id | 1.00 | 1.00 | 1.00 | 1.00 |
| extra_columns | extra_notes | 1.00 | 1.00 | 1.00 | 1.00 |
| extra_columns | extra_manager | 1.00 | 1.00 | 1.00 | 1.00 |
| extra_columns | extra_two_cols | 1.00 | 1.00 | 1.00 | 1.00 |
| mixed_date_formats | us_slash_dates | 1.00 | 1.00 | 1.00 | 1.00 |
| mixed_date_formats | mixed_parseable | 1.00 | 1.00 | 1.00 | 1.00 |
| mixed_date_formats | invalid_date_value | 1.00 | 1.00 | 1.00 | 1.00 |
| numbers_as_text_currency | dollar_commas | 1.00 | 1.00 | 1.00 | 1.00 |
| numbers_as_text_currency | plain_text_number | 1.00 | 1.00 | 1.00 | 1.00 |
| numbers_as_text_currency | unparseable_salary | 1.00 | 1.00 | 1.00 | 1.00 |
| blank_and_duplicate_rows | trailing_blank_rows | 1.00 | 1.00 | 1.00 | 1.00 |
| blank_and_duplicate_rows | duplicate_employee_id | 1.00 | 1.00 | 1.00 | 1.00 |
| blank_and_duplicate_rows | exact_duplicate_row | 1.00 | 1.00 | 1.00 | 1.00 |
| multi_sheet_wrong_sheet | data_on_sheet1 | 1.00 | 1.00 | 1.00 | 1.00 |
| multi_sheet_wrong_sheet | employees_plus_archive | 1.00 | 1.00 | 1.00 | 1.00 |
| multi_sheet_wrong_sheet | only_archive_sheet | 1.00 | 1.00 | 1.00 | 1.00 |
| title_row_and_csv | title_row_q1_export | 1.00 | 1.00 | 1.00 | 1.00 |
| title_row_and_csv | csv_canonical | 1.00 | 1.00 | 1.00 | 1.00 |
| title_row_and_csv | csv_alias_headers | 1.00 | 1.00 | 1.00 | 1.00 |
| title_row_and_csv | title_row_with_blank | 1.00 | 1.00 | 1.00 | 1.00 |
