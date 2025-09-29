frappe.ui.form.on('File', {
    refresh: function(frm) {
        // Check if field exists
        if (!frm.fields_dict.url_field) return;

        let fieldWrapper = frm.fields_dict.url_field.wrapper;

        if (frm.doc.url_field) {
            fieldWrapper.innerHTML = '';

            let a = document.createElement('a');
            a.href = frm.doc.url_field;
            a.target = '_blank';
            a.innerText = frm.doc.url_field;

            fieldWrapper.appendChild(a);
        }
    }
});