-- Join ke dimension tidak boleh menghilangkan atau menggandakan tes.
select fact.tests as fact_tests, report.tests as report_tests
from (select sum(tests) as tests from {{ ref('fct_network_performance') }}) as fact
cross join (select sum(tests) as tests from {{ ref('rpt_region_quarter') }}) as report
where fact.tests <> report.tests or report.tests is null
