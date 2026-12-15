# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from odoo.addons.mail.tests.common import BaseFunctionalTest
from odoo.exceptions import AccessError
from odoo.tools import mute_logger


class TestMailTemplateAccess(BaseFunctionalTest):

    @classmethod
    def setUpClass(cls):
        super(TestMailTemplateAccess, cls).setUpClass()
        Users = cls.env['res.users'].with_context({'no_reset_password': True, 'mail_create_nosubscribe': True})
        cls.user_settings = Users.create({
            'name': 'Sam Settings',
            'login': 'sam_settings',
            'email': 's.s@example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id, cls.env.ref('base.group_system').id])]})
        cls.user_editor = Users.create({
            'name': 'Eddie Editor',
            'login': 'eddie_editor',
            'email': 'e.ed@example.com',
            'groups_id': [(6, 0, [cls.env.ref('base.group_user').id, cls.env.ref('mail.group_mail_template_editor').id])]})
        cls.template = cls.env['mail.template'].create({
            'name': 'Access Test',
            'model_id': cls.env['ir.model']._get('res.partner').id,
            'subject': 'Hello ${object.name}',
            'body_html': '<p>Hello ${object.name}</p>',
        })
        cls.xss = '<img src="x" onerror="alert(1)"/>'

    def test_employee_can_read_not_modify(self):
        template = self.template.sudo(self.user_employee)
        self.assertEqual(template.name, 'Access Test')
        with self.assertRaises(AccessError), mute_logger('odoo.models'):
            template.write({'body_html': self.xss})
        with self.assertRaises(AccessError), mute_logger('odoo.models'):
            self.env['mail.template'].sudo(self.user_employee).create({'name': 'Evil', 'body_html': self.xss})
        with self.assertRaises(AccessError), mute_logger('odoo.models'):
            template.unlink()

    def test_employee_cannot_translate_body(self):
        with self.assertRaises(AccessError), mute_logger('odoo.models', 'odoo.addons.base.ir.ir_translation'):
            self.env['ir.translation'].sudo(self.user_employee).create({
                'type': 'model',
                'name': 'mail.template,body_html',
                'res_id': self.template.id,
                'lang': 'en_US',
                'src': '<p>Hello ${object.name}</p>',
                'value': self.xss,
            })

    def test_editor_and_admin_can_modify(self):
        for user in (self.user_editor, self.user_settings):
            template = self.template.sudo(user)
            template.write({'subject': 'By %s' % user.login})
            self.assertEqual(template.subject, 'By %s' % user.login)
            new = self.env['mail.template'].sudo(user).create({'name': 'New %s' % user.login})
            new.unlink()

    def test_body_html_keeps_jinja_statements(self):
        """ body_html is a Jinja template: statement lines must survive the
        write and be rendered (a sanitized body_html broke them). """
        body = "\n% set greeting = 'Hi'\n<div>\n<p>${greeting} ${object.name}</p>\n</div>"
        self.template.write({'body_html': body})
        self.assertEqual(self.template.body_html, body)
        partner = self.env['res.partner'].create({'name': 'Jinja Partner'})
        rendered = self.template.render_template(self.template.body_html, 'res.partner', partner.id)
        self.assertIn('Hi Jinja Partner', rendered)
