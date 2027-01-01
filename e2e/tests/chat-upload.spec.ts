import { expect, test } from "@playwright/test";
import fs from "fs";
import { ChatPage } from "../pages/ChatPage";

test.describe("SchemaCheck chat upload", () => {
  test("loads schemas and validates a correct Excel file", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.selectSchema("employees");
    await chat.uploadFile("correct_basic.xlsx");
    await chat.submit("please validate");
    await chat.expectAssistantContains(/Looks good|Validated/i);
    await chat.expectDownloadLinks();
    await expect(chat.status).toContainText(/passed|downloadable/i);
  });

  test("reports wrong header names and still offers fixed downloads", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("aliases_common.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/header|maps to expected|Renamed header|auto-fix/i);
    await chat.expectDownloadLinks();

    const download = await chat.downloadJson();
    const target = await download.path();
    expect(target).toBeTruthy();
    const payload = JSON.parse(fs.readFileSync(target!, "utf-8"));
    expect(payload[0].employee_id).toBe("E001");
  });

  test("lists missing required column issues", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("missing_salary.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/missing column 'salary'|Cannot fix missing column 'salary'/i);
  });

  test("handles shuffled column order", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("reverse_order.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/column order|Looks good|Validated/i);
    await chat.expectDownloadLinks();
  });

  test("flags extra columns", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("extra_notes.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/Unexpected column|Dropped unexpected column|notes|auto-fix/i);
  });

  test("flags invalid dates", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("invalid_date_value.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/Invalid date|Could not fix/i);
  });

  test("accepts currency-formatted numbers", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("dollar_commas.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/Looks good|Validated|JSON preview/i);
    await chat.expectDownloadLinks();
  });

  test("detects duplicate employee ids", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("duplicate_employee_id.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/Duplicate|duplicate/i);
  });

  test("reports wrong sheet names", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("data_on_sheet1.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/sheet|Employees|Sheet1/i);
  });

  test("skips title rows above headers", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("title_row_q1_export.xlsx");
    await chat.submit();
    await chat.expectAssistantContains(/title|header|Validated|Looks good|Skipped/i);
  });

  test("accepts CSV uploads", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("csv_canonical.csv");
    await chat.submit();
    await chat.expectAssistantContains(/Validated|Looks good|CSV|sheet/i);
    await chat.expectDownloadLinks();
  });

  test("rejects non-Excel files clearly", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("not_excel.txt");
    await chat.submit();
    await chat.expectAssistantContains(/Unsupported file type/i);
  });

  test("rejects empty uploads", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("empty_file.csv");
    await chat.submit();
    await chat.expectAssistantContains(/empty/i);
  });

  test("downloads corrected Excel after alias repair", async ({ page }) => {
    const chat = new ChatPage(page);
    await chat.goto();
    await chat.uploadFile("aliases_common.xlsx");
    await chat.submit();
    const download = await chat.downloadExcel();
    expect(download.suggestedFilename()).toMatch(/\.xlsx$/);
    const pathOnDisk = await download.path();
    expect(pathOnDisk).toBeTruthy();
    expect(fs.statSync(pathOnDisk!).size).toBeGreaterThan(100);
  });
});
