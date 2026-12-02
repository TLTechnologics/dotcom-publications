import React, { useState, useEffect } from 'react';
import { Author, Book } from '../types';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import { EmptyState } from '../components/ui/EmptyState';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';
import { AuthorFormModal } from '../components/authors/AuthorFormModal';
import { AuthorDetailModal } from '../components/authors/AuthorDetailModal';
import { api } from '../services/api';
import { useToast } from '../context/ToastContext';
import {
  Users,
  Search,
  Plus,
  Edit2,
  Trash2,
  BookOpen,
  Mail,
  Globe
} from 'lucide-react';

interface AuthorsPageProps {
  onRefreshStats?: () => void;
  onViewBook?: (book: Book) => void;
}

export const AuthorsPage: React.FC<AuthorsPageProps> = ({ onRefreshStats, onViewBook }) => {
  const toast = useToast();
  const [authors, setAuthors] = useState<Author[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  // Modals
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [authorToEdit, setAuthorToEdit] = useState<Author | null>(null);
  const [authorToView, setAuthorToView] = useState<Author | null>(null);
  const [authorToDelete, setAuthorToDelete] = useState<Author | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);

  useEffect(() => {
    loadAuthors();
  }, [search]);

  const latest = React.useRef(0);
  const loadAuthors = async () => {
    const request = ++latest.current;
    setLoading(true);
    try {
      const data = await api.getAuthors(search.trim() || undefined);
      if (request !== latest.current) return;
      setAuthors(data);
    } catch {
      if (request !== latest.current) return;
      toast.error('Failed to load authors');
    } finally {
      if (request === latest.current) setLoading(false);
    }
  };

  const handleDeleteConfirm = async () => {
    if (!authorToDelete) return;
    setDeleteLoading(true);
    try {
      await api.deleteAuthor(authorToDelete.id);
      toast.success('Author removed', `Profile for "${authorToDelete.name}" has been deleted`);
      setAuthorToDelete(null);
      loadAuthors();
      onRefreshStats?.();
    } catch (err: any) {
      toast.error('Failed to delete author', err.message);
    } finally {
      setDeleteLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Action Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-serif font-bold text-[#292326] tracking-tight">
            Authors
          </h2>
          <p className="text-xs text-[#82777A]">
            {authors.length} scholars, researchers, and editorial contributors
          </p>
        </div>
        <Button
          variant="primary"
          onClick={() => {
            setAuthorToEdit(null);
            setIsFormOpen(true);
          }}
          className="w-full sm:w-auto min-h-[44px]"
          icon={<Plus className="w-4 h-4" />}
        >
          Add author
        </Button>
      </div>

      {/* Search Header */}
      <div className="p-4 bg-white rounded-lg border border-[#EAE3DE] shadow-none flex items-center justify-between gap-4">
        <div className="max-w-md w-full">
          <Input
            placeholder="Search scholars by name..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            icon={<Search className="w-4 h-4 text-[#82777A]" />}
          />
        </div>
      </div>

      {/* Authors Grid */}
      {loading ? (
        <div className="p-12 text-center text-xs text-[#82777A]">Loading authors registry...</div>
      ) : authors.length === 0 ? (
        <EmptyState
          icon={<Users className="w-8 h-8" />}
          title="No authors yet"
          description="No authors match your search criteria. Create a new author profile to begin associating monographs."
          actionText="Add author"
          onAction={() => {
            setAuthorToEdit(null);
            setIsFormOpen(true);
          }}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {authors.map((author) => (
            <div
              key={author.id}
              className="p-5 rounded-lg bg-white border border-[#EAE3DE] shadow-none hover:shadow-none hover:border-[#651C32]/40 transition-all flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-start gap-3.5">
                  <img
                    src={
                      author.profile_picture ||
                      '/logo.jpg'
                    }
                    alt={author.name}
                    className="w-14 h-14 rounded-full object-cover border border-[#EAE3DE] shadow-sm shrink-0"
                  />
                  <div className="min-w-0 flex-1">
                    <h3
                      onClick={() => setAuthorToView(author)}
                      className="text-sm font-serif font-bold text-[#292326] group-hover:text-[#651C32] cursor-pointer truncate"
                    >
                      {author.name}
                    </h3>
                    <span className="text-[10px] font-semibold text-[#651C32]">{author.is_draft ? 'Draft' : 'Published'}</span>
                    {author.is_draft && !!author.publish_blockers?.length && <p className="text-[10px] text-[#82777A]">Missing: {author.publish_blockers.join(', ')}</p>}
                    <div className="flex items-center gap-1.5 mt-1 text-xs text-[#82777A]">
                      <BookOpen className="w-3.5 h-3.5 text-[#651C32]" />
                      <span className="font-semibold text-[#292326]">
                        {author.books_count || 0}
                      </span>
                      <span>Books published</span>
                    </div>
                  </div>
                </div>

                {author.bio && (
                  <p className="text-xs text-[#82777A] mt-3 line-clamp-3 leading-relaxed">
                    {author.bio}
                  </p>
                )}

                {/* Email / Website */}
                <div className="mt-3 pt-3 border-t border-[#EAE3DE] space-y-1 text-xs text-[#82777A]">
                  {author.email && (
                    <div className="flex items-center gap-2 truncate">
                      <Mail className="w-3.5 h-3.5 shrink-0 text-[#82777A]" />
                      <span className="truncate">{author.email}</span>
                    </div>
                  )}
                  {author.website && (
                    <div className="flex items-center gap-2 truncate">
                      <Globe className="w-3.5 h-3.5 shrink-0 text-[#82777A]" />
                      <a
                        href={author.website}
                        target="_blank"
                        rel="noreferrer"
                        className="truncate text-[#651C32] hover:underline"
                      >
                        {author.website.replace('https://', '')}
                      </a>
                    </div>
                  )}
                </div>
              </div>

              {/* Bottom Actions */}
              <div className="mt-4 pt-3 border-t border-[#EAE3DE] flex items-center justify-between">
                <button
                  onClick={() => setAuthorToView(author)}
                  className="min-h-[40px] text-xs font-semibold text-[#651C32] hover:text-[#431322] flex items-center gap-1"
                >
                  View books ({author.books_count || 0}) →
                </button>
                <div className="flex items-center gap-1">
                  <button
                    onClick={() => {
                      setAuthorToEdit(author);
                      setIsFormOpen(true);
                    }}
                    className="min-w-[40px] min-h-[40px] flex items-center justify-center rounded-md text-[#82777A] hover:text-[#292326] hover:bg-[#FFF6D9] transition-colors"
                    title="Edit profile"
                    aria-label="Edit author"
                  >
                    <Edit2 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => setAuthorToDelete(author)}
                    className="min-w-[40px] min-h-[40px] flex items-center justify-center rounded-md text-[#82777A] hover:text-[#B94B4B] hover:bg-rose-50 transition-colors"
                    title="Delete author"
                    aria-label="Delete author"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Author Edit Form Modal */}
      <AuthorFormModal
        isOpen={isFormOpen}
        onClose={() => {
          setIsFormOpen(false);
          setAuthorToEdit(null);
        }}
        onSuccess={() => {
          loadAuthors();
          onRefreshStats?.();
        }}
        authorToEdit={authorToEdit}
      />

      {/* Author Detail / Associated Books Modal */}
      <AuthorDetailModal
        author={authorToView}
        isOpen={!!authorToView}
        onClose={() => setAuthorToView(null)}
        onBookClick={(book) => onViewBook?.(book)}
      />

      {/* Delete Confirmation */}
      <ConfirmDialog
        isOpen={!!authorToDelete}
        onClose={() => setAuthorToDelete(null)}
        onConfirm={handleDeleteConfirm}
        title="Delete author"
        message={`Are you sure you want to delete profile for "${authorToDelete?.name}"? Books associated will remain in the catalogue.`}
        confirmText="Yes, delete author"
        loading={deleteLoading}
      />
    </div>
  );
};
