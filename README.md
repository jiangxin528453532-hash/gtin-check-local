# GTIN Check Local

An offline Python 3.10+ utility for checking GTIN check digits before importing a supplier catalog or printing barcode labels. Standard library only; no account, package install, or internet connection required.

## Checks

- Validates the modulo-10 check digit for GTIN-8 (EAN-8), GTIN-12 (UPC-A), GTIN-13 (EAN-13) and GTIN-14.
- Pads valid identifiers to 14 digits to detect duplicate representations across input lengths.
- Audits a UTF-8 CSV without copying unrelated columns or invalid raw data into reports.
- Creates new reports exclusively rather than overwriting existing files.

A passing result means **structurally valid**, not a valid GS1 assignment, product identity, barcode print quality, or permission to use a number. A checksum can pass for an unassigned identifier. This is not a registry lookup, barcode image generator/scanner, GS1-128 parser, or UPC-E expansion utility. Do not enter an eight-digit UPC-E as GTIN-8.

### Try it

Run commands from this directory. The numeric values below are synthetic arithmetic examples, not claimed product assignments; do not print them on goods.

```sh
python3 -m gtin_check digit 1234567
# 12345670
python3 -m gtin_check digit 00000000001
# 000000000017
python3 -m gtin_check check 12345670 000000000017 12345671
# JSON lines for valid and invalid results; exit 1 due to the final code
```

CSV input example (UTF-8, optionally with BOM):

```csv
description,gtin
Test A,000000000017
Test B,00000000000017
Test C,12345671
```

```sh
python3 -m gtin_check audit example.csv --output report.csv
# exit 1, but report.csv is created with findings
```

Use `--column barcode` for a differently named (case-sensitive) column. A report contains:

```csv
line,status,issue,gtin14,expected_digit,first_line
2,valid,,00000000000017,7,
3,duplicate,repeated_gtin14,00000000000017,7,2
4,invalid,check_digit_mismatch,,0,
```

Duplicate means the same 14-digit canonical number was found earlier in the file; it is a review hint, not proof of a business error. Check the first occurrence using `first_line`. Line numbers count physical source lines; quoted multi-line records are located by the starting line. Missing, unsupported-length, or mismatched cells are invalid; the report never echoes malformed raw input or cells from unrelated columns.

Check digits are computed by weighting the rightmost body digit by 3, the next by 1, alternating, summing, and choosing the digit that makes the sum divisible by ten.

### CLI behavior and limitations

- Exit 0: successful calculation or no findings.
- Exit 1: invalid code(s) and/or canonical duplicates; the report is still available.
- Exit 2: incorrect arguments, malformed CSV structure (including blank records, wrong column counts, duplicate/empty header names), file I/O, or invalid UTF-8. Input parse failures do not open the output file.
- GTINs must contain literal ASCII digits only; no trimming, Unicode digit conversion, spaces, scientific notation, or omitted leading zeroes.
- Preserve leading zeroes: export and import all GTIN columns as **text** in spreadsheet software.
- The audit holds the report rows and seen GTINs in memory. Use manageable batch sizes.
- A header-only CSV is valid with no findings; it does not establish that products exist.
- Existing paths are never overwritten. A normal write failure attempts to remove an incomplete report, but crashes or interruptions can leave partial files. Standard output may also be redirected by the caller; take care not to redirect onto an input file.
- This software never reads unrelated files or contacts remote services. Reports include valid GTIN values; review before sharing.

Run automated tests:

```sh
python3 -m unittest discover -s tests -v
```

## 中文说明

GTIN Check Local 是一个纯本地的商品条码数字校验工具。适合小商家在导入供应商商品档案、整理标签数据之前检查 GTIN-8、GTIN-12（UPC-A）、GTIN-13（EAN-13）与 GTIN-14 的长度、校验位和重复表示。不安装第三方依赖，不联网，不读取无关文件。

```sh
python3 -m gtin_check digit 1234567
python3 -m gtin_check check 12345670 12345671
python3 -m gtin_check audit example.csv -o report.csv
```

- CSV 必须为 UTF-8，可带 BOM；默认校验列名为 `gtin`，也可以用 `--column barcode` 指定其他列。
- 校验通过的号码会左侧补零至 14 位；不同长度但归一化一致的记录标记 `duplicate`，方便查重。
- 退出码 0 表示未发现问题；1 表示存在错误或重复但报告正常生成；2 表示参数、文件或格式错误。
- 不覆盖已有报告，不回写输入，不在结果中输出无效原始内容或无关字段。保留合法条码数字的报告仍需谨慎分享。
- 请将条码列设置为“文本”格式，以免 Excel 等软件删除前导零。
- 号码结构有效并不代表 GS1 已分配、真实商品、获得授权或印刷质量合格。本工具不进行商品查询，不解析 UPC-E、GS1-128，不生成或扫描条码图片。示例为合成测试数字，不是可用于销售商品的已分配条码。
- 大文件需注意内存占用；CSV 结构错误会终止处理。运行测试见上方命令。

MIT License. See [LICENSE](LICENSE).
