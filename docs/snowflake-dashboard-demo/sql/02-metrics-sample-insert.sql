-- ==============================================================================
-- 模块：XBRL_METRICS_SAMPLE 完整建表与 INSERT 语句脚本
-- 说明：包含完整的 CREATE TABLE 及 31 行 INSERT INTO 语句，适用于任何 SQL 环境
-- ==============================================================================

USE ROLE SYSADMIN;
USE DATABASE TEST_DATA_DB;
USE SCHEMA DASHBOARD_DEMO;
USE WAREHOUSE TEST_DATA_LAB_WH_WRITE;

CREATE OR REPLACE TABLE XBRL_METRICS_SAMPLE (
    ELEMENT_ID STRING,
    ITEM_NAME STRING,
    CONTEXT_ID STRING,
    RELATIVE_YEAR STRING,
    CONSOLIDATED_INDIVIDUAL STRING,
    PERIOD_POINT STRING,
    UNIT_ID STRING,
    UNIT STRING,
    METRIC_VALUE STRING
);

INSERT INTO XBRL_METRICS_SAMPLE (ELEMENT_ID, ITEM_NAME, CONTEXT_ID, RELATIVE_YEAR, CONSOLIDATED_INDIVIDUAL, PERIOD_POINT, UNIT_ID, UNIT, METRIC_VALUE) VALUES
  ('"jpdei_cor:NumberOfSubmissionDEI"', '"提出回数、DEI"', '"FilingDateInstant"', '"提出日時点"', '"その他"', '"時点"', '"pure"', '""', '"1"'),
  ('"jpcrp_cor:NetSalesSummaryOfBusinessResults"', '"売上高、経営指標等"', '"Prior4YearDuration"', '"四期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"657847000000"'),
  ('"jpcrp_cor:NetSalesSummaryOfBusinessResults"', '"売上高、経営指標等"', '"Prior3YearDuration"', '"三期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"688655000000"'),
  ('"jpcrp_cor:NetSalesSummaryOfBusinessResults"', '"売上高、経営指標等"', '"Prior2YearDuration"', '"前々期"', '"その他"', '"期間"', '"JPY"', '"円"', '"708538000000"'),
  ('"jpcrp_cor:NetSalesSummaryOfBusinessResults"', '"売上高、経営指標等"', '"Prior1YearDuration"', '"前期"', '"その他"', '"期間"', '"JPY"', '"円"', '"678395000000"'),
  ('"jpcrp_cor:NetSalesSummaryOfBusinessResults"', '"売上高、経営指標等"', '"CurrentYearDuration"', '"当期"', '"その他"', '"期間"', '"JPY"', '"円"', '"788669000000"'),
  ('"jpcrp_cor:OrdinaryIncomeLossSummaryOfBusinessResults"', '"経常利益又は経常損失（△）、経営指標等"', '"Prior4YearDuration"', '"四期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"52723000000"'),
  ('"jpcrp_cor:OrdinaryIncomeLossSummaryOfBusinessResults"', '"経常利益又は経常損失（△）、経営指標等"', '"Prior3YearDuration"', '"三期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"59699000000"'),
  ('"jpcrp_cor:OrdinaryIncomeLossSummaryOfBusinessResults"', '"経常利益又は経常損失（△）、経営指標等"', '"Prior2YearDuration"', '"前々期"', '"その他"', '"期間"', '"JPY"', '"円"', '"68355000000"'),
  ('"jpcrp_cor:OrdinaryIncomeLossSummaryOfBusinessResults"', '"経常利益又は経常損失（△）、経営指標等"', '"Prior1YearDuration"', '"前期"', '"その他"', '"期間"', '"JPY"', '"円"', '"69036000000"'),
  ('"jpcrp_cor:OrdinaryIncomeLossSummaryOfBusinessResults"', '"経常利益又は経常損失（△）、経営指標等"', '"CurrentYearDuration"', '"当期"', '"その他"', '"期間"', '"JPY"', '"円"', '"38249000000"'),
  ('"jpcrp_cor:ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults"', '"親会社株主に帰属する当期純利益又は親会社株主に帰属する当期純損失（△）、経営指標等"', '"Prior4YearDuration"', '"四期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"33886000000"'),
  ('"jpcrp_cor:ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults"', '"親会社株主に帰属する当期純利益又は親会社株主に帰属する当期純損失（△）、経営指標等"', '"Prior3YearDuration"', '"三期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"38939000000"'),
  ('"jpcrp_cor:ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults"', '"親会社株主に帰属する当期純利益又は親会社株主に帰属する当期純損失（△）、経営指標等"', '"Prior2YearDuration"', '"前々期"', '"その他"', '"期間"', '"JPY"', '"円"', '"47219000000"'),
  ('"jpcrp_cor:ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults"', '"親会社株主に帰属する当期純利益又は親会社株主に帰属する当期純損失（△）、経営指標等"', '"Prior1YearDuration"', '"前期"', '"その他"', '"期間"', '"JPY"', '"円"', '"45277000000"'),
  ('"jpcrp_cor:ProfitLossAttributableToOwnersOfParentSummaryOfBusinessResults"', '"親会社株主に帰属する当期純利益又は親会社株主に帰属する当期純損失（△）、経営指標等"', '"CurrentYearDuration"', '"当期"', '"その他"', '"期間"', '"JPY"', '"円"', '"21565000000"'),
  ('"jpcrp_cor:ComprehensiveIncomeSummaryOfBusinessResults"', '"包括利益、経営指標等"', '"Prior4YearDuration"', '"四期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"38181000000"'),
  ('"jpcrp_cor:ComprehensiveIncomeSummaryOfBusinessResults"', '"包括利益、経営指標等"', '"Prior3YearDuration"', '"三期前"', '"その他"', '"期間"', '"JPY"', '"円"', '"50314000000"'),
  ('"jpcrp_cor:ComprehensiveIncomeSummaryOfBusinessResults"', '"包括利益、経営指標等"', '"Prior2YearDuration"', '"前々期"', '"その他"', '"期間"', '"JPY"', '"円"', '"79396000000"'),
  ('"jpcrp_cor:ComprehensiveIncomeSummaryOfBusinessResults"', '"包括利益、経営指標等"', '"Prior1YearDuration"', '"前期"', '"その他"', '"期間"', '"JPY"', '"円"', '"59885000000"'),
  ('"jpcrp_cor:ComprehensiveIncomeSummaryOfBusinessResults"', '"包括利益、経営指標等"', '"CurrentYearDuration"', '"当期"', '"その他"', '"期間"', '"JPY"', '"円"', '"46233000000"'),
  ('"jpcrp_cor:NetAssetsSummaryOfBusinessResults"', '"純資産額、経営指標等"', '"Prior4YearInstant"', '"四期前時点"', '"その他"', '"時点"', '"JPY"', '"円"', '"374239000000"'),
  ('"jpcrp_cor:NetAssetsSummaryOfBusinessResults"', '"純資産額、経営指標等"', '"Prior3YearInstant"', '"三期前時点"', '"その他"', '"時点"', '"JPY"', '"円"', '"410197000000"'),
  ('"jpcrp_cor:NetAssetsSummaryOfBusinessResults"', '"純資産額、経営指標等"', '"Prior2YearInstant"', '"前々期末"', '"その他"', '"時点"', '"JPY"', '"円"', '"477326000000"'),
  ('"jpcrp_cor:NetAssetsSummaryOfBusinessResults"', '"純資産額、経営指標等"', '"Prior1YearInstant"', '"前期末"', '"その他"', '"時点"', '"JPY"', '"円"', '"538054000000"'),
  ('"jpcrp_cor:NetAssetsSummaryOfBusinessResults"', '"純資産額、経営指標等"', '"CurrentYearInstant"', '"当期末"', '"その他"', '"時点"', '"JPY"', '"円"', '"568309000000"'),
  ('"jpcrp_cor:TotalAssetsSummaryOfBusinessResults"', '"総資産額、経営指標等"', '"Prior4YearInstant"', '"四期前時点"', '"その他"', '"時点"', '"JPY"', '"円"', '"2949704000000"'),
  ('"jpcrp_cor:TotalAssetsSummaryOfBusinessResults"', '"総資産額、経営指標等"', '"Prior3YearInstant"', '"三期前時点"', '"その他"', '"時点"', '"JPY"', '"円"', '"3151624000000"'),
  ('"jpcrp_cor:TotalAssetsSummaryOfBusinessResults"', '"総資産額、経営指標等"', '"Prior2YearInstant"', '"前々期末"', '"その他"', '"時点"', '"JPY"', '"円"', '"3390324000000"'),
  ('"jpcrp_cor:TotalAssetsSummaryOfBusinessResults"', '"総資産額、経営指標等"', '"Prior1YearInstant"', '"前期末"', '"その他"', '"時点"', '"JPY"', '"円"', '"3580361000000"'),
  ('"jpcrp_cor:TotalAssetsSummaryOfBusinessResults"', '"総資産額、経営指標等"', '"CurrentYearInstant"', '"当期末"', '"その他"', '"時点"', '"JPY"', '"円"', '"3843725000000"');