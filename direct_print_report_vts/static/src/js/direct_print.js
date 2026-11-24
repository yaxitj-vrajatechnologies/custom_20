/** @odoo-module **/

import { registry } from "@web/core/registry";
import { getReportUrl } from "@web/webclient/actions/reports/utils";

registry.category("actions").add("direct_print_document", (env, action) => {
    const activeIds = action.params?.active_ids || [];
    if (!activeIds.length) return;

    const reportName = action.params.report_name;
    if (!reportName) return;

    const reportAction = {
        report_name: reportName,
        report_type: "qweb-pdf",
        context: { active_ids: activeIds },
    };

    const url = getReportUrl(reportAction, "pdf");

    const iframe = document.createElement("iframe");
    iframe.style.display = "none";
    iframe.src = url;

    document.body.appendChild(iframe);

    iframe.onload = () => {
        iframe.contentWindow.focus();
        iframe.contentWindow.print();
        
    };
});