"""Dispatch data through the same archive operations for CLI and HTTP."""
from pixrelay.crossover import comparison, compare_cells, contrasts, coverage_by_order, inspection, stability, timing_buckets, timing_extremes
from pixrelay.exercise import bench, cache_surface, demo, influence, loss_trace, path_practice, replay, reordering, sizing
from pixrelay.journal import reconcile, release_lookup, restore_preview, save_image, scroll, snapshot, trace_window, transact, verify_image, verify_trial_receipts
from pixrelay.measurements import between, block_samples, coldest, fields, filter_elapsed, manifest, merge_batches, provenance_by_block
from pixrelay.queueing import operate
from pixrelay.rendering import checked_sheet, compare, decode_sheet, difference_sheet, read_receipts, render_ranges, tone_bands

from .contracts import routes


def execute(path, action, data):
    fields(data,())
    if action=='healthz':
        return {'status':'ok','service':'pixrelay'}
    if action=='routes':
        return routes()
    if action=='events':
        return scroll(path,data.get('cursor',0),data.get('limit',100))
    if action=='reconcile':
        return reconcile(path,data['window'])
    if action=='inspect':
        return inspection(data)
    if action=='contrast':
        return contrasts(data)
    if action=='timing-extremes':
        return timing_extremes(data)
    if action=='compare':
        return comparison(data['before'],data['after'])
    if action=='merge-input':
        return merge_batches(data['batches'])
    if action=='check-block':
        return block_samples(data['batch'],data['block'])
    if action=='compare-input':
        return between(data['before'],data['after'])
    if action=='trace-window':
        return trace_window(path,data['window'])
    if action=='verify-trials':
        return verify_trial_receipts(path,data['window'])
    if action=='coverage-manifest':
        return manifest(data)
    if action=='coldest':
        return coldest(data['batch'],data['order'],data['count'])
    if action=='filter-elapsed':
        return filter_elapsed(data['batch'],data['first'],data['last'])
    if action=='stability':
        return stability(data)
    if action=='timing-buckets':
        return timing_buckets(data['batch'],data['step'])
    if action=='decode-sheet':
        return decode_sheet(data)
    if action=='sheet-delta':
        return difference_sheet(data['before'],data['after'])
    if action=='range-render':
        return render_ranges(data['tiles'])
    if action=='review-images':
        return read_receipts(data['receipts'])
    if action=='sizing':
        return sizing(data)
    if action=='practice':
        return path_practice(path,data)
    if action=='loss-trace':
        return loss_trace(data)
    if action=='influence':
        return influence(data)
    if action=='release-lookup':
        return release_lookup(path,data['window'],data['profile'])
    if action=='restore-preview':
        return restore_preview(path,data['window'])
    if action=='cells':
        return compare_cells(data['batch'],data['block'])
    if action=='order-coverage':
        return coverage_by_order(data)
    if action=='block-provenance':
        return provenance_by_block(data)
    if action=='tone-bands':
        return tone_bands(data['images'],data['cuts'])
    if action=='checked-sheet':
        return checked_sheet(data['receipts'])
    if action=='cache-surface':
        return cache_surface(data)
    if action=='compare-render':
        return compare(data['pixels'])
    if action=='demo':
        return demo(path,data)
    if action=='bench':
        return bench(data)
    if action=='fuzz':
        return replay(data)
    if action=='reorder':
        return reordering(data)
    if action=='export':
        return save_image(path,data['path'],execute(path,'artifact',{'window':data['window'],'job':data['job']}))
    if action=='verify':
        return verify_image(data['path'])
    if action=='snapshot':
        return snapshot(path,data['window'],data['path'])
    return transact(path,action,data,operate)
