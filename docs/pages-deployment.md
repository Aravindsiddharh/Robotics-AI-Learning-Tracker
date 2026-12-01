# v2.1.1 dashboard deployment

Review repository history, issues, logs and data for sensitive information before making it public. Review the MIT license and copyright holder before adopting it.

The staging script preserves web/ and the paths of selected tracked JSON files. Inspect the actual dashboard fetch paths and add required filenames to DATA_NAMES (or adjust root-absolute URLs for the project-site prefix) before merging. The site root redirects to web/. The hourly workflow refreshes data committed by other workflows, including commits made with GITHUB_TOKEN that do not trigger push workflows. Scheduled jobs may be delayed.

Enable Pages in repository Settings > Pages > Source > GitHub Actions after changing repository visibility. Merge the patch on main, then dispatch pages.yml on main. Verify the deployed site and all data requests; the static site cannot persist configuration changes directly. Use the existing authenticated CLI workflow.

For local access run python3 scripts/serve_dashboard.py. It binds only to loopback. Do not expose this server to the Internet.
