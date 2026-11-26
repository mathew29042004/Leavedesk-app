import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen, waitFor, within } from '@testing-library/angular';
import userEvent from '@testing-library/user-event';
import { makeRequest, signIn } from '../../../testing/data';
import { MyLeavePage } from './my-leave-page';

describe('MyLeavePage', () => {
  let server: HttpTestingController;

  beforeEach(async () => {
    signIn();
    await render(MyLeavePage, {
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    server = TestBed.inject(HttpTestingController);
  });

  function list() {
    // the page itself asks for 8 rows, the coming up part asks for more
    return server.expectOne(
      (call) => call.url === '/api/leave-requests' && call.params.get('limit') === '8',
    );
  }

  it('shows loading, then the rows', async () => {
    expect(screen.getAllByRole('status').length).toBe(2);
    list().flush({ items: [makeRequest(1)], next_cursor: null });
    expect(await screen.findByText('Reason 1')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Cancel' })).toBeTruthy();
  });

  it('asks before cancelling, then reloads', async () => {
    list().flush({ items: [makeRequest(1)], next_cursor: null });
    await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
    const dialog = within(await screen.findByRole('dialog'));
    server.expectNone('/api/leave-requests/1');
    await userEvent.click(dialog.getByRole('button', { name: 'Cancel' }));
    await waitFor(() => server.expectOne('/api/leave-requests/1').flush(makeRequest(1)));
    list();
  });

  it('does nothing when the user goes back', async () => {
    list().flush({ items: [makeRequest(1)], next_cursor: null });
    await userEvent.click(await screen.findByRole('button', { name: 'Cancel' }));
    const dialog = within(await screen.findByRole('dialog'));
    await userEvent.click(dialog.getByRole('button', { name: 'Back' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    server.expectNone('/api/leave-requests/1');
  });

  it('shows the empty text', async () => {
    list().flush({ items: [], next_cursor: null });
    expect(await screen.findByText('No requests found')).toBeTruthy();
  });

  it('shows the error and a button to try again', async () => {
    list().flush(null, { status: 500, statusText: 'Error' });
    expect(await screen.findByRole('button', { name: 'Try again' })).toBeTruthy();
  });

  it('shows the history of a request', async () => {
    list().flush({ items: [makeRequest(1)], next_cursor: null });
    await userEvent.click(await screen.findByRole('button', { name: 'History' }));
    const dialog = within(await screen.findByRole('dialog'));
    server.expectOne('/api/leave-requests/1/history').flush([
      { action: 'SUBMITTED', actor_name: 'Divya Nair', at: '2026-11-25T09:00:00Z' },
      { action: 'APPROVED', actor_name: 'Latha Menon', at: '2026-11-26T10:30:00Z' },
    ]);
    expect(await dialog.findByText(/by Latha Menon/)).toBeTruthy();
    expect(dialog.getByText('Submitted')).toBeTruthy();
  });

  it('offers a calendar file only for approved leave', async () => {
    const approved = { ...makeRequest(2), status: 'APPROVED' as const };
    list().flush({ items: [makeRequest(1), approved], next_cursor: null });
    expect(await screen.findAllByRole('button', { name: 'Add to calendar' })).toHaveLength(1);
  });
});
