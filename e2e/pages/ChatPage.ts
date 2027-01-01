import { expect, Locator, Page, Download } from "@playwright/test";
import path from "path";

export class ChatPage {
  readonly page: Page;
  readonly schemaSelect: Locator;
  readonly fileInput: Locator;
  readonly messageInput: Locator;
  readonly sendButton: Locator;
  readonly messages: Locator;
  readonly status: Locator;
  readonly autofixToggle: Locator;
  readonly fileLabel: Locator;

  constructor(page: Page) {
    this.page = page;
    this.schemaSelect = page.locator("#schemaSelect");
    this.fileInput = page.locator("#fileInput");
    this.messageInput = page.locator("#messageInput");
    this.sendButton = page.locator("#sendButton");
    this.messages = page.locator("#messages");
    this.status = page.locator("#status");
    this.autofixToggle = page.locator("#autofixToggle");
    this.fileLabel = page.locator("#fileLabel");
  }

  async goto(): Promise<void> {
    await this.page.goto("/");
    await expect(this.schemaSelect).toBeVisible();
    await expect(this.schemaSelect.locator("option").first()).not.toHaveCount(0);
  }

  async selectSchema(schemaId: string): Promise<void> {
    await this.schemaSelect.selectOption(schemaId);
  }

  async uploadFile(fixtureRelativePath: string): Promise<void> {
    const absolute = path.resolve(__dirname, "..", "fixtures", fixtureRelativePath);
    await this.fileInput.setInputFiles(absolute);
    await expect(this.fileLabel).toContainText(path.basename(fixtureRelativePath));
  }

  async submit(message = ""): Promise<void> {
    if (message) {
      await this.messageInput.fill(message);
    }
    await this.sendButton.click();
  }

  async expectAssistantContains(text: string | RegExp): Promise<void> {
    const assistant = this.messages.locator(".bubble.assistant").last();
    await expect(assistant).toContainText(text);
  }

  async expectDownloadLinks(): Promise<void> {
    const row = this.messages.locator(".bubble.assistant").last().locator(".download-row");
    await expect(row.getByText("Corrected Excel")).toBeVisible();
    await expect(row.getByText("JSON data")).toBeVisible();
    await expect(row.getByText("Validation report")).toBeVisible();
  }

  async downloadJson(): Promise<Download> {
    const [download] = await Promise.all([
      this.page.waitForEvent("download"),
      this.messages
        .locator(".bubble.assistant")
        .last()
        .locator(".download-link", { hasText: "JSON data" })
        .click(),
    ]);
    return download;
  }

  async downloadExcel(): Promise<Download> {
    const [download] = await Promise.all([
      this.page.waitForEvent("download"),
      this.messages
        .locator(".bubble.assistant")
        .last()
        .locator(".download-link", { hasText: "Corrected Excel" })
        .click(),
    ]);
    return download;
  }
}
