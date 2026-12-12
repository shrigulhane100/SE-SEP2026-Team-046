import { useRef, useState } from 'react';
import { Camera, ExternalLink, FileText, Link2, Plus, Trash2, Upload } from 'lucide-react';
import { toast } from 'sonner';
import { Avatar, Button, Card, Field, Input, Select } from '../ui';
import { openProtectedFile } from '../../api/client';
import { profileService } from '../../services/profileService';
import { act } from '../../lib/utils';

const LINK_PRESETS = ['LinkedIn', 'GitHub', 'Portfolio', 'Google Scholar', 'Website', 'Other'];

export function AvatarEditor({ user, onChanged }) {
  const inputRef = useRef(null);
  const [busy, setBusy] = useState(false);

  const pickFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
      toast.error('Profile picture must be 2 MB or smaller.');
      return;
    }
    setBusy(true);
    try {
      await profileService.uploadAvatar(file);
      toast.success('Profile picture updated');
      await onChanged();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    try {
      await profileService.deleteAvatar();
      toast.success('Profile picture removed');
      await onChanged();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="mb-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <Avatar name={user.name} src={user.avatar_url} size={72} />
          <div>
            <h2 className="font-bold">Profile picture</h2>
            <p className="text-xs text-gray-500 mt-0.5">PNG, JPG, or WEBP up to 2 MB.</p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <input
            ref={inputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="hidden"
            onChange={pickFile}
          />
          <Button
            type="button"
            variant="outline"
            size="sm"
            loading={busy}
            onClick={() => inputRef.current?.click()}
          >
            <Camera size={15} /> {user.avatar_url ? 'Change photo' : 'Upload photo'}
          </Button>
          {user.avatar_url && (
            <Button
              type="button"
              variant="dangerOutline"
              size="sm"
              loading={busy}
              onClick={remove}
            >
              <Trash2 size={15} /> Remove
            </Button>
          )}
        </div>
      </div>
    </Card>
  );
}

export function ResumeAndLinksEditor({
  resumeUrl,
  resumeFilename,
  links = [],
  onResumeUrlChange,
  onLinksChange,
  onRefresh,
}) {
  const pdfRef = useRef(null);
  const [busy, setBusy] = useState(false);
  const [preset, setPreset] = useState('LinkedIn');
  const [customLabel, setCustomLabel] = useState('');
  const [linkUrl, setLinkUrl] = useState('');

  const uploadPdf = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      toast.error('Resume PDF must be 5 MB or smaller.');
      return;
    }
    setBusy(true);
    try {
      const updated = await profileService.uploadResume(file);
      toast.success('Resume uploaded');
      onResumeUrlChange(updated.profile.resume_url || '', updated.profile.resume_filename || '');
      await onRefresh();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const removeResume = async () => {
    if (resumeUrl?.startsWith('/api/')) {
      setBusy(true);
      try {
        await profileService.deleteResume();
        toast.success('Resume removed');
        onResumeUrlChange('', '');
        await onRefresh();
      } catch (err) {
        toast.error(err.message);
      } finally {
        setBusy(false);
      }
    } else {
      onResumeUrlChange('', '');
    }
  };

  const addLink = () => {
    const lbl = (preset === 'Other' ? customLabel : preset).trim();
    const url = linkUrl.trim();
    if (!lbl) {
      toast.error('Enter a label for the link.');
      return;
    }
    if (!/^https?:\/\/.+/i.test(url)) {
      toast.error('Enter a valid URL starting with https:// or http://');
      return;
    }
    if (links.length >= 10) {
      toast.error('You can attach up to 10 links.');
      return;
    }
    onLinksChange([...links, { label: lbl, url }]);
    setLinkUrl('');
    setCustomLabel('');
  };

  const isUploadedFile = resumeUrl?.startsWith('/api/');

  return (
    <Card>
      <h2 className="font-bold mb-1">Resume & link attachments</h2>
      <p className="text-xs text-gray-500 mb-4">
        Share your resume and external links (LinkedIn, GitHub, Portfolio, Scholar) so mentors or students and admins can review your background.
      </p>

      <div className="grid gap-5">
        <div className="p-4 rounded-xl bg-ivory border border-black/5 grid gap-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="text-sm font-semibold flex items-center gap-1.5">
                <FileText size={16} className="text-brand" /> Resume
              </div>
              <div className="text-xs text-gray-500">Upload a PDF (max 5 MB) or provide an external resume URL below.</div>
            </div>
            <div className="flex flex-wrap gap-2">
              <input
                ref={pdfRef}
                type="file"
                accept="application/pdf,.pdf"
                className="hidden"
                onChange={uploadPdf}
              />
              <Button
                type="button"
                size="sm"
                variant="outline"
                loading={busy}
                onClick={() => pdfRef.current?.click()}
              >
                <Upload size={14} /> {isUploadedFile ? 'Replace PDF' : 'Upload PDF'}
              </Button>
              {resumeUrl && (
                <>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() => act(() => openProtectedFile(resumeUrl, resumeFilename || 'resume.pdf'))}
                  >
                    <ExternalLink size={14} /> View
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="dangerOutline"
                    loading={busy}
                    onClick={removeResume}
                  >
                    <Trash2 size={14} /> Remove
                  </Button>
                </>
              )}
            </div>
          </div>

          {isUploadedFile ? (
            <div className="text-xs text-emerald-700 font-medium">
              Uploaded file: {resumeFilename || 'resume.pdf'}
            </div>
          ) : (
            <Field label="Or paste external Resume link (Google Drive / Website)">
              <Input
                placeholder="https://drive.google.com/..."
                value={resumeUrl || ''}
                onChange={(e) => onResumeUrlChange(e.target.value, '')}
              />
            </Field>
          )}
        </div>

        <div className="grid gap-3">
          <div className="text-sm font-semibold flex items-center gap-1.5">
            <Link2 size={16} className="text-brand" /> Link attachments
          </div>

          {links.length > 0 && (
            <ul className="grid gap-2">
              {links.map((item, idx) => (
                <li
                  key={`${item.label}-${idx}`}
                  className="flex items-center justify-between gap-3 px-3 py-2 rounded-xl bg-ivory border border-black/5 text-sm"
                >
                  <div className="min-w-0 flex items-center gap-2">
                    <span className="font-semibold text-brand shrink-0">{item.label}:</span>
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-gray-600 hover:text-brand truncate underline"
                    >
                      {item.url}
                    </a>
                  </div>
                  <button
                    type="button"
                    onClick={() => onLinksChange(links.filter((_, i) => i !== idx))}
                    className="text-red-600 hover:bg-red-50 p-1 rounded-lg shrink-0"
                    aria-label={`Remove ${item.label}`}
                  >
                    <Trash2 size={14} />
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div className="grid sm:grid-cols-12 gap-2 items-end">
            <div className="sm:col-span-3">
              <Field label="Label">
                <Select value={preset} onChange={(e) => setPreset(e.target.value)}>
                  {LINK_PRESETS.map((p) => <option key={p} value={p}>{p}</option>)}
                </Select>
              </Field>
            </div>
            {preset === 'Other' && (
              <div className="sm:col-span-3">
                <Field label="Custom label">
                  <Input
                    placeholder="e.g. Kaggle"
                    value={customLabel}
                    onChange={(e) => setCustomLabel(e.target.value)}
                  />
                </Field>
              </div>
            )}
            <div className={preset === 'Other' ? 'sm:col-span-4' : 'sm:col-span-7'}>
              <Field label="URL">
                <Input
                  placeholder="https://linkedin.com/in/your-profile"
                  value={linkUrl}
                  onChange={(e) => setLinkUrl(e.target.value)}
                />
              </Field>
            </div>
            <div className="sm:col-span-2">
              <Button type="button" variant="outline" className="w-full" onClick={addLink}>
                <Plus size={15} /> Add
              </Button>
            </div>
          </div>
          <p className="text-xs text-gray-400">Click "Save profile" below after adding or removing links.</p>
        </div>
      </div>
    </Card>
  );
}

export function AttachmentsView({ resumeUrl, resumeFilename, links = [] }) {
  if (!resumeUrl && (!links || links.length === 0)) {
    return <p className="text-sm text-gray-500">No resume or external links attached yet.</p>;
  }
  return (
    <div className="grid gap-3">
      {resumeUrl && (
        <div>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => act(() => openProtectedFile(resumeUrl, resumeFilename || 'resume.pdf'))}
          >
            <FileText size={15} /> View Resume {resumeFilename ? `(${resumeFilename})` : ''}
          </Button>
        </div>
      )}
      {links && links.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {links.map((item, idx) => (
            <a
              key={`${item.label}-${idx}`}
              href={item.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-pale text-brand text-xs font-semibold hover:bg-brand hover:text-white transition"
            >
              <ExternalLink size={12} /> {item.label}
            </a>
          ))}
        </div>
      )}
    </div>
  );
}
