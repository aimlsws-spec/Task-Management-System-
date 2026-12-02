import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  BookOpen,
  Briefcase,
  Building2,
  CheckCircle2,
  ChevronRight,
  Edit2,
  Layers,
  Mail,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  UserCheck,
  X,
} from "lucide-react";
import { useEffect, useState, useRef, useMemo, type FormEvent, type DragEvent } from "react";
import { Badge, Button, Card, EmptyState, ErrorNote, Field, Input, PageHeader, Spinner } from "@/components/ui";
import { api, apiUpload, resolveApiAssetUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type Company = {
  id: number;
  name: string;
  code: string;
  logo_url: string | null;
  is_active: boolean;
  created_at: string;
};

type CompanyLeader = {
  user_id: number | null;
  email: string;
  full_name: string;
  post_name: string;
  granted_at: string;
  is_pending?: boolean;
  invite_id?: number;
};

const SUGGESTED_POSTS = ["CEO", "COO", "Managing Director", "Chief Product Officer", "VP Operations"];

function slugify(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9]/g, "").slice(0, 15);
}

export function Companies() {
  const { me } = useAuth();
  const qc = useQueryClient();
  const isOwner = Boolean(me?.roles?.includes("owner"));

  const [showAddModal, setShowAddModal] = useState(false);
  const [editingCompany, setEditingCompany] = useState<Company | null>(null);

  // Form states for creation
  const [newName, setNewName] = useState("");
  const [newLogoUrl, setNewLogoUrl] = useState("");
  const [newLogoPreview, setNewLogoPreview] = useState<string | null>(null);
  const [isUploadingLogo, setIsUploadingLogo] = useState(false);
  const [newAuthEmail, setNewAuthEmail] = useState("");
  const [newPostName, setNewPostName] = useState("");

  // Edit states
  const [editName, setEditName] = useState("");
  const [editLogoUrl, setEditLogoUrl] = useState("");
  const [editLogoPreview, setEditLogoPreview] = useState<string | null>(null);
  const [editIsActive, setEditIsActive] = useState(true);

  // In-card authorize leadership state
  const [assignCompId, setAssignCompId] = useState<number | null>(null);
  const [authEmail, setAuthEmail] = useState("");
  const [authPostName, setAuthPostName] = useState("");
  const [knowledgeComp, setKnowledgeComp] = useState<Company | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const editFileInputRef = useRef<HTMLInputElement>(null);

  const companiesQuery = useQuery({
    queryKey: ["companies"],
    queryFn: () => api<Company[]>("/companies"),
  });

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["companies"] });
    qc.invalidateQueries({ queryKey: ["company-leaders"] });
    qc.invalidateQueries({ queryKey: ["role-invites"] });
  };

  const handleLogoUpload = async (file: File, isEdit = false) => {
    try {
      setIsUploadingLogo(true);
      const res = await apiUpload<{ logo_url: string }>("/companies/upload-logo", file);
      if (isEdit) {
        setEditLogoUrl(res.logo_url);
        setEditLogoPreview(res.logo_url);
      } else {
        setNewLogoUrl(res.logo_url);
        setNewLogoPreview(res.logo_url);
      }
    } catch (err) {
      alert(err instanceof Error ? err.message : "Failed to upload logo");
    } finally {
      setIsUploadingLogo(false);
    }
  };

  const createCompany = useMutation({
    mutationFn: () =>
      api<Company>("/companies", {
        body: {
          name: newName.trim(),
          logo_url: newLogoUrl.trim() || null,
          authorized_email: newAuthEmail.trim() || null,
          post_name: newPostName.trim() || null,
        },
      }),
    onSuccess: () => {
      setNewName("");
      setNewLogoUrl("");
      setNewLogoPreview(null);
      setNewAuthEmail("");
      setNewPostName("");
      setShowAddModal(false);
      invalidate();
    },
  });

  const updateCompany = useMutation({
    mutationFn: (companyId: number) =>
      api<Company>(`/companies/${companyId}`, {
        method: "PATCH",
        body: {
          name: editName.trim(),
          logo_url: editLogoUrl.trim() || null,
          is_active: editIsActive,
        },
      }),
    onSuccess: () => {
      setEditingCompany(null);
      invalidate();
    },
  });

  const deleteCompany = useMutation({
    mutationFn: (companyId: number) =>
      api(`/companies/${companyId}`, {
        method: "DELETE",
      }),
    onSuccess: invalidate,
  });

  const assignLeader = useMutation({
    mutationFn: ({ companyId, email, postName }: { companyId: number; email: string; postName?: string }) =>
      api(`/companies/${companyId}/ceos`, {
        body: {
          email: email.trim(),
          post_name: postName?.trim() || null,
        },
      }),
    onSuccess: () => {
      setAuthEmail("");
      setAuthPostName("");
      setAssignCompId(null);
      invalidate();
    },
  });

  const removeLeader = useMutation({
    mutationFn: ({ companyId, userId }: { companyId: number; userId: number }) =>
      api(`/companies/${companyId}/ceos/${userId}`, {
        method: "DELETE",
      }),
    onSuccess: invalidate,
  });

  const revokeInvite = useMutation({
    mutationFn: (inviteId: number) =>
      api(`/role-invites/${inviteId}`, {
        method: "DELETE",
      }),
    onSuccess: invalidate,
  });

  const companiesList = companiesQuery.data ?? [];
  const isFirstTimeSetup = isOwner && companiesQuery.isSuccess && companiesList.length === 0;

  const generatedSlug = useMemo(() => slugify(newName), [newName]);

  return (
    <>
      <PageHeader
        title="Companies"
        subtitle="Multi-Company Organization & Executive Management. As the Founder, you hold overall authority across all enterprises, orchestrating organizational structure, brand identity, and appointing authorized leadership."
        actions={
          isOwner &&
          !isFirstTimeSetup && (
            <Button
              onClick={() => setShowAddModal(true)}
              className="bg-indigo-600 hover:bg-indigo-700 text-white shadow-xs transition-transform hover:-translate-y-0.5 active:translate-y-0"
            >
              <Plus size={16} className="mr-1 inline" /> Add Company
            </Button>
          )
        }
      />

      <ErrorNote
        error={
          createCompany.error ??
          updateCompany.error ??
          deleteCompany.error ??
          assignLeader.error ??
          removeLeader.error ??
          revokeInvite.error
        }
      />

      {/* First-Time Founder Company Establishment Wizard */}
      {isFirstTimeSetup && (
        <div className="mb-10 max-w-5xl mx-auto">
          <div className="relative overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-xl">
            {/* Top decorative gradient accent */}
            <div className="h-1.5 w-full bg-gradient-to-r from-indigo-500 via-purple-500 to-blue-500" />

            <div className="p-6 sm:p-10">
              {/* Header */}
              <div className="max-w-2xl mb-8">
                <div className="inline-flex items-center gap-2 rounded-full bg-amber-50 border border-amber-200/80 px-3 py-1 text-xs font-semibold text-amber-800 shadow-xs mb-3.5">
                  <span>👑</span>
                  <span>FOUNDER WORKSPACE INITIALIZATION</span>
                </div>
                <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
                  Establish Your First Enterprise
                </h2>
                <p className="mt-2 text-sm text-slate-600 leading-relaxed">
                  Welcome, Founder. Configure your primary organization to activate team collaboration, department structure, and operational leadership.
                </p>
              </div>

              {/* Two-Column Form & Live Preview Grid */}
              <div className="grid gap-8 lg:grid-cols-[1.25fr_0.85fr] items-start">
                {/* Form Column */}
                <form
                  onSubmit={(e: FormEvent) => {
                    e.preventDefault();
                    createCompany.mutate();
                  }}
                  className="space-y-6"
                >
                  {/* Field 1: Company Name */}
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold uppercase tracking-wider text-slate-700 flex items-center justify-between">
                      <span>Enterprise Name *</span>
                      <span className="text-[11px] font-normal text-slate-400">Required</span>
                    </label>
                    <div className="relative">
                      <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3.5 text-slate-400">
                        <Building2 size={16} />
                      </div>
                      <Input
                        required
                        minLength={2}
                        placeholder="e.g. SeaWind Technologies"
                        value={newName}
                        onChange={(e) => setNewName(e.target.value)}
                        className="pl-10 h-11 text-sm bg-white border-slate-300 focus:border-indigo-600 focus:ring-4 focus:ring-indigo-100"
                      />
                    </div>
                    {generatedSlug && (
                      <div className="flex items-center gap-1.5 text-xs text-slate-500 pt-1">
                        <span className="text-slate-400 font-mono text-[11px]">System Code:</span>
                        <span className="font-mono font-semibold text-indigo-700 bg-indigo-50 border border-indigo-100 px-2 py-0.5 rounded text-[11px]">
                          {generatedSlug.toUpperCase()}
                        </span>
                        <CheckCircle2 size={13} className="text-green-600" />
                      </div>
                    )}
                  </div>

                  {/* Field 2: Logo Uploader */}
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold uppercase tracking-wider text-slate-700 block">
                      Brand Identity (Company Logo)
                    </label>
                    <LogoDropzone
                      previewUrl={newLogoPreview}
                      isUploading={isUploadingLogo}
                      onSelectFile={(f) => handleLogoUpload(f, false)}
                      onRemove={() => {
                        setNewLogoUrl("");
                        setNewLogoPreview(null);
                      }}
                      fileInputRef={fileInputRef}
                    />
                  </div>

                  {/* Field 3: Authorized Leadership (CEO/COO/MD) */}
                  <div className="rounded-xl border border-indigo-100 bg-gradient-to-b from-indigo-50/50 to-slate-50/50 p-4 sm:p-5 space-y-4">
                    <div className="flex items-start gap-2.5">
                      <div className="p-1.5 rounded-lg bg-indigo-100 text-indigo-700 shrink-0">
                        <ShieldCheck size={18} />
                      </div>
                      <div>
                        <div className="text-xs font-bold uppercase tracking-wider text-slate-900">
                          Appoint Executive Leadership (Optional)
                        </div>
                        <p className="text-xs text-slate-500 mt-0.5">
                          Appoint a CEO, COO, or Managing Director now. They will receive immediate executive authority upon sign-up.
                        </p>
                      </div>
                    </div>

                    {/* Quick Post Name Chips */}
                    <div>
                      <div className="text-[11px] font-medium text-slate-600 mb-1.5">
                        Quick Designation:
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {SUGGESTED_POSTS.map((post) => (
                          <button
                            key={post}
                            type="button"
                            onClick={() => setNewPostName(post)}
                            className={`px-2.5 py-1 text-xs rounded-lg border transition-all ${
                              newPostName === post
                                ? "bg-indigo-600 text-white border-indigo-600 font-semibold shadow-xs"
                                : "bg-white text-slate-700 border-slate-200 hover:border-slate-300 hover:bg-slate-50"
                            }`}
                          >
                            {post}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1">
                        <span className="text-xs font-medium text-slate-700">Executive Email</span>
                        <div className="relative">
                          <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-slate-400">
                            <Mail size={15} />
                          </div>
                          <Input
                            type="email"
                            placeholder="executive@company.com"
                            value={newAuthEmail}
                            onChange={(e) => setNewAuthEmail(e.target.value)}
                            className="pl-9 h-10 text-xs bg-white"
                          />
                        </div>
                      </div>

                      <div className="space-y-1">
                        <span className="text-xs font-medium text-slate-700">Designation / Title</span>
                        <div className="relative">
                          <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3 text-slate-400">
                            <Briefcase size={15} />
                          </div>
                          <Input
                            placeholder="e.g. Chief Executive Officer"
                            value={newPostName}
                            onChange={(e) => setNewPostName(e.target.value)}
                            className="pl-9 h-10 text-xs bg-white"
                          />
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Action Button */}
                  <div className="pt-2">
                    <Button
                      type="submit"
                      disabled={createCompany.isPending || isUploadingLogo || !newName.trim()}
                      className="w-full h-11 text-sm font-semibold bg-gradient-to-r from-indigo-600 to-indigo-700 hover:from-indigo-700 hover:to-indigo-800 text-white shadow-md hover:shadow-lg transition-all transform hover:-translate-y-0.5 active:translate-y-0"
                    >
                      {createCompany.isPending ? (
                        <>
                          <Spinner /> Establishing Enterprise…
                        </>
                      ) : (
                        <>
                          Create Enterprise & Launch Workspace <ArrowRight size={16} className="ml-1" />
                        </>
                      )}
                    </Button>
                  </div>
                </form>

                {/* Right Column: Live Enterprise Preview Card */}
                <div className="space-y-4">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Live Enterprise Preview
                  </div>

                  <div className="rounded-2xl border border-slate-200/90 bg-gradient-to-b from-white via-slate-50/50 to-indigo-50/30 p-5 shadow-sm space-y-4">
                    {/* Live Header */}
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3 min-w-0">
                        {newLogoPreview ? (
                          <div className="h-14 w-14 shrink-0 rounded-xl border border-slate-200 bg-white p-1.5 shadow-sm overflow-hidden flex items-center justify-center">
                            <img src={newLogoPreview} alt="Logo" className="h-full w-full object-contain" />
                          </div>
                        ) : (
                          <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-indigo-800 text-white font-bold text-lg shadow-sm">
                            {newName ? newName.slice(0, 2).toUpperCase() : <Building2 size={24} />}
                          </div>
                        )}
                        <div className="min-w-0 flex-1">
                          <h3 className="font-bold text-slate-900 text-base truncate">
                            {newName.trim() || "Your Enterprise"}
                          </h3>
                          <div className="flex items-center gap-1.5 mt-0.5">
                            <span className="font-mono text-xs text-indigo-700 font-semibold bg-indigo-50 px-1.5 py-0.5 rounded border border-indigo-100">
                              {generatedSlug ? generatedSlug.toUpperCase() : "SLUG"}
                            </span>
                            <span className="text-[11px] text-slate-400">· Root Company</span>
                          </div>
                        </div>
                      </div>

                      <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 border border-emerald-200 shrink-0">
                        <span className="h-1.5 w-1.5 rounded-full bg-emerald-500 animate-pulse" />
                        Active
                      </span>
                    </div>

                    {/* Appointed Leader Preview */}
                    <div className="rounded-xl border border-slate-200 bg-white p-3 space-y-1.5 text-xs">
                      <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                        Authorized Leadership Scope
                      </div>
                      {newAuthEmail ? (
                        <div className="flex items-center justify-between gap-2 rounded-lg bg-indigo-50/80 p-2 border border-indigo-100">
                          <div className="flex items-center gap-2 truncate">
                            <UserCheck size={15} className="text-indigo-600 shrink-0" />
                            <span className="font-medium text-slate-900 truncate">{newAuthEmail}</span>
                          </div>
                          <Badge tone="purple">{newPostName || "Executive"}</Badge>
                        </div>
                      ) : (
                        <p className="text-slate-400 italic text-[11px]">
                          No external executive appointed yet (Founder direct administration).
                        </p>
                      )}
                    </div>

                    {/* Core Architectural Pillars */}
                    <div className="space-y-2 pt-2 border-t border-slate-100 text-xs text-slate-600">
                      <div className="flex items-center gap-2">
                        <Layers size={14} className="text-indigo-500 shrink-0" />
                        <span>Isolated department hierarchies & reporting</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <ShieldCheck size={14} className="text-indigo-500 shrink-0" />
                        <span>Dual-tier executive authority (Founder / CEO / COO)</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <Sparkles size={14} className="text-indigo-500 shrink-0" />
                        <span>Real-time deadline tracking & transparent audit</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Add Company Modal (when companies already exist) */}
      {showAddModal && !isFirstTimeSetup && (
        <Card className="mb-8 border-indigo-200 bg-gradient-to-b from-indigo-50/40 via-white to-white p-6 shadow-md">
          <div className="flex items-center justify-between pb-3.5 border-b border-indigo-100">
            <div className="flex items-center gap-2">
              <Building2 size={18} className="text-indigo-600" />
              <h3 className="font-bold text-slate-900 text-base">Add New Company</h3>
            </div>
            <button
              type="button"
              onClick={() => setShowAddModal(false)}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            >
              <X size={18} />
            </button>
          </div>
          <form
            onSubmit={(e: FormEvent) => {
              e.preventDefault();
              createCompany.mutate();
            }}
            className="mt-5 space-y-5"
          >
            <div className="grid gap-5 md:grid-cols-2">
              <div className="space-y-1.5">
                <Field label="Company Name *">
                  <Input
                    required
                    minLength={2}
                    placeholder="e.g. Acme Corporation"
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    className="h-10 text-sm"
                  />
                </Field>
                {generatedSlug && (
                  <div className="flex items-center gap-1.5 text-xs text-slate-500 pt-0.5">
                    <span className="text-slate-400 font-mono text-[11px]">System Code:</span>
                    <span className="font-mono font-semibold text-indigo-700 bg-indigo-50 border border-indigo-100 px-2 py-0.5 rounded text-[11px]">
                      {generatedSlug.toUpperCase()}
                    </span>
                  </div>
                )}
              </div>

              {/* Logo Upload */}
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-700 block">
                  Company Logo
                </label>
                <LogoDropzone
                  previewUrl={newLogoPreview}
                  isUploading={isUploadingLogo}
                  onSelectFile={(f) => handleLogoUpload(f, false)}
                  onRemove={() => {
                    setNewLogoUrl("");
                    setNewLogoPreview(null);
                  }}
                  fileInputRef={fileInputRef}
                  compact={true}
                />
              </div>
            </div>

            {/* Send Invitation to Authorized Leadership */}
            <div className="rounded-xl border border-indigo-100 bg-slate-50/70 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div className="text-xs font-bold uppercase tracking-wider text-slate-800">
                  Appoint Executive Leadership (Optional)
                </div>
                <div className="flex flex-wrap gap-1">
                  {SUGGESTED_POSTS.slice(0, 3).map((post) => (
                    <button
                      key={post}
                      type="button"
                      onClick={() => setNewPostName(post)}
                      className={`px-2 py-0.5 text-[11px] rounded border transition-all ${
                        newPostName === post
                          ? "bg-indigo-600 text-white border-indigo-600 font-semibold"
                          : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      {post}
                    </button>
                  ))}
                </div>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Authorized Person Email">
                  <Input
                    type="email"
                    placeholder="e.g. ceo@company.com"
                    value={newAuthEmail}
                    onChange={(e) => setNewAuthEmail(e.target.value)}
                    className="h-10 text-xs bg-white"
                  />
                </Field>
                <Field label="Post / Designation Name">
                  <Input
                    placeholder="e.g. CEO, COO, Managing Director"
                    value={newPostName}
                    onChange={(e) => setNewPostName(e.target.value)}
                    className="h-10 text-xs bg-white"
                  />
                </Field>
              </div>
            </div>

            <div className="flex justify-end gap-2.5 pt-3 border-t border-slate-100">
              <Button type="button" variant="outline" onClick={() => setShowAddModal(false)}>
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={createCompany.isPending || !newName.trim()}
                className="bg-indigo-600 hover:bg-indigo-700 text-white shadow-xs"
              >
                {createCompany.isPending ? "Creating…" : "Create Company"}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Edit Company Modal */}
      {editingCompany && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <Card className="w-full max-w-md p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3.5 border-b border-slate-100">
              <div className="flex items-center gap-2">
                <Edit2 size={16} className="text-indigo-600" />
                <h3 className="font-bold text-slate-900">Edit Company</h3>
              </div>
              <button
                type="button"
                onClick={() => setEditingCompany(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              >
                <X size={18} />
              </button>
            </div>

            <form
              onSubmit={(e: FormEvent) => {
                e.preventDefault();
                updateCompany.mutate(editingCompany.id);
              }}
              className="mt-4 space-y-4"
            >
              <Field label="Company Name *">
                <Input
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="h-10 text-sm"
                />
              </Field>

              {/* Logo Upload in Edit */}
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-700 block">
                  Company Logo
                </label>
                <LogoDropzone
                  previewUrl={editLogoPreview}
                  isUploading={isUploadingLogo}
                  onSelectFile={(f) => handleLogoUpload(f, true)}
                  onRemove={() => {
                    setEditLogoUrl("");
                    setEditLogoPreview(null);
                  }}
                  fileInputRef={editFileInputRef}
                  compact={true}
                />
              </div>

              <div className="flex items-center gap-2.5 pt-2">
                <input
                  type="checkbox"
                  id="editIsActive"
                  checked={editIsActive}
                  onChange={(e) => setEditIsActive(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <label htmlFor="editIsActive" className="text-xs font-semibold text-slate-700 select-none cursor-pointer">
                  Company is active in the workspace
                </label>
              </div>

              <div className="flex justify-end gap-2.5 pt-4 border-t border-slate-100">
                <Button type="button" variant="outline" onClick={() => setEditingCompany(null)}>
                  Cancel
                </Button>
                <Button
                  type="submit"
                  disabled={updateCompany.isPending || !editName.trim()}
                  className="bg-indigo-600 hover:bg-indigo-700 text-white shadow-xs"
                >
                  {updateCompany.isPending ? "Saving…" : "Save Changes"}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}

      {/* Companies Grid */}
      <div className="space-y-4">
        {companiesQuery.isLoading ? (
          <Spinner />
        ) : !companiesList.length ? (
          !isFirstTimeSetup && (
            <EmptyState
              icon={<Building2 size={24} />}
              title="No companies found"
              hint="Create a company using the button above."
            />
          )
        ) : (
          <div className="grid gap-5 md:grid-cols-2">
            {companiesList.map((company) => (
              <CompanyCard
                key={company.id}
                company={company}
                isOwner={isOwner}
                assignCompId={assignCompId}
                setAssignCompId={setAssignCompId}
                authEmail={authEmail}
                setAuthEmail={setAuthEmail}
                authPostName={authPostName}
                setAuthPostName={setAuthPostName}
                onAssignLeader={(arg) => assignLeader.mutate({ companyId: company.id, ...arg })}
                onRemoveLeader={(userId) => removeLeader.mutate({ companyId: company.id, userId })}
                onRevokeInvite={(inviteId) => revokeInvite.mutate(inviteId)}
                onEditCompany={(c) => {
                  setEditingCompany(c);
                  setEditName(c.name);
                  setEditLogoUrl(c.logo_url ?? "");
                  setEditLogoPreview(c.logo_url);
                  setEditIsActive(c.is_active);
                }}
                onDeleteCompany={(c) => {
                  if (confirm(`Are you sure you want to delete company "${c.name}"? This action cannot be undone.`)) {
                    deleteCompany.mutate(c.id);
                  }
                }}
                onOpenKnowledge={(c) => setKnowledgeComp(c)}
                isAssigning={assignLeader.isPending}
              />
            ))}
          </div>
        )}
      </div>

      {knowledgeComp && (
        <CompanyKnowledgeModal
          company={knowledgeComp}
          onClose={() => setKnowledgeComp(null)}
        />
      )}
    </>
  );
}

function LogoDropzone({
  previewUrl,
  isUploading,
  onSelectFile,
  onRemove,
  fileInputRef,
  compact = false,
}: {
  previewUrl: string | null;
  isUploading: boolean;
  onSelectFile: (file: File) => void;
  onRemove: () => void;
  fileInputRef: React.RefObject<HTMLInputElement | null>;
  compact?: boolean;
}) {
  const [isDragOver, setIsDragOver] = useState(false);

  const onDrag = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === "dragover") setIsDragOver(true);
    if (e.type === "dragleave") setIsDragOver(false);
  };

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) onSelectFile(file);
  };

  return (
    <div>
      <input
        ref={fileInputRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,image/svg+xml"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onSelectFile(file);
        }}
      />

      {previewUrl ? (
        <div className="flex items-center gap-3.5 rounded-xl border border-slate-200 bg-white p-3 shadow-xs">
          <div className="relative h-14 w-14 shrink-0 rounded-lg border border-slate-200 bg-white p-1 overflow-hidden shadow-xs flex items-center justify-center">
            <img src={resolveApiAssetUrl(previewUrl) ?? undefined} alt="Logo" className="h-full w-full object-contain" />
          </div>
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
              <CheckCircle2 size={14} className="text-emerald-600" />
              <span>Brand Logo Active</span>
            </div>
            <div className="flex items-center gap-2 mt-1">
              <button
                type="button"
                disabled={isUploading}
                onClick={() => fileInputRef.current?.click()}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-800 transition-colors cursor-pointer"
              >
                {isUploading ? "Uploading…" : "Replace Image"}
              </button>
              <span className="text-slate-300">·</span>
              <button
                type="button"
                onClick={onRemove}
                className="text-xs font-medium text-slate-400 hover:text-red-600 transition-colors cursor-pointer"
              >
                Remove
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div
          onDragOver={onDrag}
          onDragLeave={onDrag}
          onDrop={onDrop}
          onClick={() => fileInputRef.current?.click()}
          className={`cursor-pointer rounded-xl border-2 border-dashed transition-all flex items-center justify-center ${
            compact ? "p-3.5" : "p-6"
          } ${
            isDragOver
              ? "border-indigo-500 bg-indigo-50/60"
              : "border-slate-300 hover:border-slate-400 bg-slate-50/70 hover:bg-slate-50"
          }`}
        >
          <div className="flex flex-col items-center text-center">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-indigo-600 shadow-xs border border-slate-200 mb-2">
              <Upload size={18} />
            </div>
            <div className="text-xs font-semibold text-slate-800">
              {isUploading ? "Uploading image…" : "Click or drag logo here"}
            </div>
            {!compact && (
              <div className="mt-1 flex flex-wrap justify-center gap-1 text-[11px] text-slate-400">
                <span>PNG</span>·<span>JPG</span>·<span>SVG</span>·<span>WebP</span>
                <span>(up to 5MB)</span>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

function CompanyCard({
  company,
  isOwner,
  assignCompId,
  setAssignCompId,
  authEmail,
  setAuthEmail,
  authPostName,
  setAuthPostName,
  onAssignLeader,
  onRemoveLeader,
  onRevokeInvite,
  onEditCompany,
  onDeleteCompany,
  onOpenKnowledge,
  isAssigning,
}: {
  company: Company;
  isOwner: boolean;
  assignCompId: number | null;
  setAssignCompId: (id: number | null) => void;
  authEmail: string;
  setAuthEmail: (email: string) => void;
  authPostName: string;
  setAuthPostName: (post: string) => void;
  onAssignLeader: (arg: { email: string; postName?: string }) => void;
  onRemoveLeader: (userId: number) => void;
  onRevokeInvite?: (inviteId: number) => void;
  onEditCompany: (c: Company) => void;
  onDeleteCompany: (c: Company) => void;
  onOpenKnowledge: (c: Company) => void;
  isAssigning: boolean;
}) {
  const leadersQuery = useQuery({
    queryKey: ["company-leaders", company.id],
    queryFn: () => api<CompanyLeader[]>(`/companies/${company.id}/ceos`),
  });

  const isAssigningThis = assignCompId === company.id;
  const [imgFailed, setImgFailed] = useState(false);
  const logoSrc = resolveApiAssetUrl(company.logo_url);
  useEffect(() => {
    setImgFailed(false);
  }, [company.logo_url]);

  return (
    <Card className="p-6 flex flex-col justify-between border-slate-200/90 shadow-xs hover:shadow-md hover:border-slate-300 transition-all">
      <div>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3.5 min-w-0">
            {logoSrc && !imgFailed ? (
              <div className="h-12 w-12 shrink-0 rounded-xl border border-slate-200 bg-white p-1 overflow-hidden shadow-xs flex items-center justify-center">
                <img src={logoSrc} alt={company.name} onError={() => setImgFailed(true)} className="h-full w-full object-contain" />
              </div>
            ) : (
              <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-indigo-700 text-white font-bold text-sm shadow-xs">
                {company.code.slice(0, 3).toUpperCase()}
              </div>
            )}
            <div className="min-w-0">
              <h3 className="font-bold text-slate-900 text-base truncate">{company.name}</h3>
              <div className="flex items-center gap-1.5 mt-0.5">
                <span className="font-mono text-xs text-indigo-700 font-semibold bg-indigo-50 px-1.5 py-0.5 rounded border border-indigo-100">
                  {company.code.toUpperCase()}
                </span>
                <span className="text-[11px] text-slate-400">· Company #{company.id}</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold border ${
                company.is_active
                  ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                  : "bg-slate-100 text-slate-600 border-slate-200"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${company.is_active ? "bg-emerald-500" : "bg-slate-400"}`} />
              {company.is_active ? "Active" : "Inactive"}
            </span>

            {isOwner && (
              <div className="flex items-center gap-1 pl-1">
                <button
                  type="button"
                  onClick={() => onEditCompany(company)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition-colors cursor-pointer"
                  title="Edit Company"
                >
                  <Edit2 size={15} />
                </button>
                <button
                  type="button"
                  onClick={() => onDeleteCompany(company)}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 transition-colors cursor-pointer"
                  title="Delete Company"
                >
                  <Trash2 size={15} />
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Authorized Leadership Section */}
        <div className="mt-5 border-t border-slate-100 pt-4">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
            <span>Authorized Leadership</span>
            {isOwner && !isAssigningThis && (
              <button
                type="button"
                onClick={() => {
                  setAssignCompId(company.id);
                  setAuthEmail("");
                  setAuthPostName("");
                }}
                className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold transition-colors cursor-pointer"
              >
                + Appoint Leader
              </button>
            )}
          </div>

          {leadersQuery.isLoading ? (
            <div className="py-2"><Spinner /></div>
          ) : leadersQuery.data && leadersQuery.data.length > 0 ? (
            <div className="space-y-1.5">
              {leadersQuery.data.map((leader) => (
                <div
                  key={leader.user_id ? `user-${leader.user_id}` : `invite-${leader.invite_id || leader.email}`}
                  className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50/80 px-3 py-2 text-xs"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    {leader.is_pending ? (
                      <Mail size={15} className="text-amber-500 shrink-0" />
                    ) : (
                      <UserCheck size={15} className="text-indigo-600 shrink-0" />
                    )}
                    <span className="font-semibold text-slate-900 truncate">
                      {leader.is_pending ? leader.email : leader.full_name}
                    </span>
                    <Badge tone="purple">{leader.post_name || "Executive"}</Badge>
                    {leader.is_pending ? (
                      <Badge tone="orange">Waiting for sign-up</Badge>
                    ) : (
                      <span className="text-slate-400 font-mono text-[11px] hidden sm:inline">({leader.email})</span>
                    )}
                  </div>
                  {isOwner && (
                    <button
                      type="button"
                      onClick={() => {
                        if (leader.is_pending && leader.invite_id) {
                          if (confirm(`Cancel and revoke pending leadership invitation for ${leader.email}?`)) {
                            onRevokeInvite?.(leader.invite_id);
                          }
                        } else if (leader.user_id) {
                          if (confirm(`Revoke leadership access for ${leader.full_name} on ${company.name}?`)) {
                            onRemoveLeader(leader.user_id);
                          }
                        }
                      }}
                      className="text-slate-400 hover:text-red-600 ml-2 rounded p-1 cursor-pointer transition-colors"
                      title={leader.is_pending ? "Cancel invitation" : "Revoke leadership access"}
                    >
                      <X size={14} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400 italic">No authorized leadership appointed yet.</p>
          )}

          {/* Authorize Leadership Inline Form */}
          {isOwner && isAssigningThis && (
            <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50/60 p-3.5 space-y-3">
              <div className="flex items-center justify-between">
                <div className="text-xs font-bold text-slate-800">
                  Appoint Leader for {company.name}:
                </div>
                <div className="flex flex-wrap gap-1">
                  {SUGGESTED_POSTS.slice(0, 3).map((post) => (
                    <button
                      key={post}
                      type="button"
                      onClick={() => setAuthPostName(post)}
                      className={`px-2 py-0.5 text-[10px] rounded border transition-all cursor-pointer ${
                        authPostName === post
                          ? "bg-indigo-600 text-white border-indigo-600 font-semibold"
                          : "bg-white text-slate-600 border-slate-200 hover:bg-slate-50"
                      }`}
                    >
                      {post}
                    </button>
                  ))}
                </div>
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                <Input
                  type="email"
                  placeholder="Leader email (e.g. coo@company.com)"
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  className="text-xs h-9 bg-white"
                />
                <Input
                  placeholder="Designation (e.g. CEO, COO, Director)"
                  value={authPostName}
                  onChange={(e) => setAuthPostName(e.target.value)}
                  className="text-xs h-9 bg-white"
                />
              </div>
              <div className="flex justify-end gap-2 pt-1">
                <Button
                  className="py-1 px-3 text-xs"
                  variant="outline"
                  onClick={() => {
                    setAssignCompId(null);
                    setAuthEmail("");
                    setAuthPostName("");
                  }}
                >
                  Cancel
                </Button>
                <Button
                  className="py-1 px-3 text-xs bg-indigo-600 hover:bg-indigo-700 text-white"
                  disabled={!authEmail.trim() || isAssigning}
                  onClick={() => {
                    if (authEmail.trim()) {
                      onAssignLeader({ email: authEmail.trim(), postName: authPostName.trim() });
                    }
                  }}
                >
                  {isAssigning ? "Sending…" : "Authorize & Send Invite"}
                </Button>
              </div>
            </div>
          )}
        </div>

        {/* AI Domain Knowledge */}
        <div className="mt-4 border-t border-slate-100 pt-3">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wider text-slate-500 mb-1">
            <span>AI Knowledge & Memory</span>
            <button
              type="button"
              onClick={() => onOpenKnowledge(company)}
              className="inline-flex items-center gap-1.5 text-xs text-indigo-600 hover:text-indigo-800 font-semibold cursor-pointer"
            >
              <BookOpen className="h-3.5 w-3.5" />
              Manage Knowledge
            </button>
          </div>
          <p className="text-[11px] text-slate-500">
            Terms & products learned by the AI for this company.
          </p>
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-slate-100 text-[11px] text-slate-400 flex justify-between items-center">
        <span>Created {new Date(company.created_at).toLocaleDateString()}</span>
        <button
          type="button"
          onClick={() => onEditCompany(company)}
          className="text-slate-500 hover:text-slate-800 font-medium inline-flex items-center gap-1 cursor-pointer"
        >
          Manage Details <ChevronRight size={13} />
        </button>
      </div>
    </Card>
  );
}

type KnowledgeEntity = {
  id: number;
  company_id: number;
  entity_key: string;
  entity_name: string;
  entity_type: string;
  description: string;
  tech_stack: string | null;
  default_notes: string | null;
  updated_at: string | null;
};

function CompanyKnowledgeModal({ company, onClose }: { company: Company; onClose: () => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [tech, setTech] = useState("");
  const [showAdd, setShowAdd] = useState(false);

  const entitiesQuery = useQuery({
    queryKey: ["ai-entities", company.id],
    queryFn: () => api<KnowledgeEntity[]>("/ai/entities", { params: { company_id: company.id } }),
  });

  const learnMutation = useMutation({
    mutationFn: () =>
      api("/ai/learn-entity", {
        method: "POST",
        body: {
          company_id: company.id,
          entity_name: name.trim(),
          description: desc.trim(),
          tech_stack: tech.trim() || null,
        },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ai-entities", company.id] });
      setName("");
      setDesc("");
      setTech("");
      setShowAdd(false);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) =>
      api(`/ai/entities/${id}`, {
        method: "DELETE",
        params: { company_id: company.id },
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ai-entities", company.id] });
    },
  });

  const entities = entitiesQuery.data ?? [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
      <Card className="w-full max-w-lg p-6 shadow-2xl">
        <div className="flex items-center justify-between pb-3.5 border-b border-slate-100">
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-indigo-600" />
            <h3 className="font-bold text-slate-900">AI Knowledge — {company.name}</h3>
          </div>
          <button type="button" onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 cursor-pointer">
            <X size={18} />
          </button>
        </div>

        <div className="mt-4 space-y-4 max-h-[60vh] overflow-y-auto">
          <div className="flex items-center justify-between">
            <p className="text-xs text-slate-500">
              Concepts and products registered for AI recommendations in this company.
            </p>
            {!showAdd && (
              <Button onClick={() => setShowAdd(true)} className="py-1 px-2.5 text-xs">
                <Plus size={14} className="mr-1 inline" /> Add Concept
              </Button>
            )}
          </div>

          {showAdd && (
            <Card className="p-3.5 border-indigo-100 bg-indigo-50/50 space-y-3">
              <Field label="Entity / Product Name *">
                <Input
                  required
                  placeholder="e.g. SeaWind Portal, Logistics Hub"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="bg-white text-xs h-9"
                />
              </Field>
              <Field label="Description *">
                <Input
                  required
                  placeholder="e.g. Core SaaS client management platform"
                  value={desc}
                  onChange={(e) => setDesc(e.target.value)}
                  className="bg-white text-xs h-9"
                />
              </Field>
              <Field label="Tech Stack / Keywords (optional)">
                <Input
                  placeholder="e.g. React, Python, MySQL, AWS"
                  value={tech}
                  onChange={(e) => setTech(e.target.value)}
                  className="bg-white text-xs h-9"
                />
              </Field>
              <div className="flex justify-end gap-2 pt-1">
                <Button variant="outline" className="py-1 px-3 text-xs" onClick={() => setShowAdd(false)}>
                  Cancel
                </Button>
                <Button
                  className="py-1 px-3 text-xs bg-indigo-600 text-white"
                  disabled={!name.trim() || !desc.trim() || learnMutation.isPending}
                  onClick={() => learnMutation.mutate()}
                >
                  {learnMutation.isPending ? "Saving…" : "Save to Knowledge"}
                </Button>
              </div>
            </Card>
          )}

          {entitiesQuery.isLoading ? (
            <Spinner />
          ) : !entities.length ? (
            <p className="text-xs text-slate-400 italic py-4 text-center">
              No custom AI domain concepts registered yet for this company.
            </p>
          ) : (
            <div className="space-y-2">
              {entities.map((ent) => (
                <div
                  key={ent.id}
                  className="flex items-start justify-between rounded-xl border border-slate-200 bg-white p-3 text-xs"
                >
                  <div className="space-y-1">
                    <div className="font-semibold text-slate-900">{ent.entity_name}</div>
                    <p className="text-slate-600">{ent.description}</p>
                    {ent.tech_stack && (
                      <div className="text-[11px] font-mono text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded w-fit">
                        {ent.tech_stack}
                      </div>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => deleteMutation.mutate(ent.id)}
                    className="text-slate-400 hover:text-red-600 p-1 rounded cursor-pointer"
                    title="Delete entity"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="flex justify-end pt-4 border-t border-slate-100 mt-4">
          <Button variant="outline" onClick={onClose}>
            Close
          </Button>
        </div>
      </Card>
    </div>
  );
}
