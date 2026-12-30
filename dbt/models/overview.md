{% docs __overview__ %}

# Indonesia Internet Speed

These models turn open Speedtest by Ookla data into a star schema of internet speed for the 514 regencies and cities of Indonesia.

- **staging**: one view per source, with the same columns for every quarter
- **intermediate**: matches each map tile to a country and a regency or city
- **marts**: 2 fact tables, 4 dimensions, and 2 reporting tables for the dashboard

Click the round button in the bottom right corner to see how the models depend on each other.

This site is built by GitHub Actions from one quarter (Q3 2026). The full project covers Q1 2019 to Q3 2026.

[Code](https://github.com/kikiiramdhani123/indonesia-internet-speed-pipeline) | [Dashboard](https://datastudio.google.com/reporting/a67bdbd6-e508-474e-879c-4d1ebc6e41cf)

{% enddocs %}
