"""Real sensor values, injected delivery: timing correctness is not an accuracy theorem.

VISUALIZE ONLY. Read Cody's COMPLETE 2026-09-12 timing handoff and immutable
10_timing_uliss.npz. Every annotation numeral comes from cache summaries;
ECDF sorting and byte/percentage conversion are graphical transformations.
No filtering, physical models, scoring, or downsampling is performed here.

LAYOUT PLAN: 5.5 x 5.2 inch. Top (a): four metric rows across full width,
arrival-as-epoch triangles above replay circles, each value in its own row
stripe; all marks stay below a two-item encoding key. A separate middle band
records drop-late admissions and its mean/max, so losing results remain seen.
Bottom (b): injected latency ECDF; (c): admission-versus-numeric-payload sweep,
each point directly labelled by its history horizon. Footer discloses real
recording/injected delivery and scope. Z: light scaffold; gray connectors;
coral wrong-current marks; teal replay hero; text in clear offset space.
"""
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from plotstyle import save, DATA, WARM_PALETTE, NEUTRAL_GRAY, INK, leader
from provenance import write_prov

NAME = '10_timing_results'
CACHE = DATA / '10_timing_uliss.npz'
z = np.load(CACHE, allow_pickle=False)
p = json.loads(str(z['provenance_json']))
assert not p['fast'], 'The chapter figure requires the declared full case-study cache.'
assert p['data_source']['kind'] == 'mixed'
assert str(z['span']) == p['span']
SLATE, CORAL, TEAL, AMBER, SAGE = WARM_PALETTE
arms = [str(a) for a in z['arm_names']]
metrics = [str(a) for a in z['metric_names']]
wrong, drop, replay = [arms.index(a) for a in ['wrong_current','drop_late','replay_3']]
sweep = [i for i,a in enumerate(arms) if a.startswith('replay_')]
summary = z['error_summary_m']
assert metrics == ['p50','mean','p90','max']
# A changed outcome needs a new editorial claim, not a preserved annotation.
assert summary[replay,0] < summary[wrong,0]
assert np.all(summary[replay,1:] > summary[wrong,1:])
assert int(z['admitted_count'][replay]) == int(z['unique_fix_count'])
assert float(z['parity_mean_max_abs']) <= float(z['parity_tolerance'])
assert float(z['parity_covariance_max_abs']) <= float(z['parity_tolerance'])

def dec(value, places=2):
    return format(Decimal(str(float(value))).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP), f'.{places}f')

def compact(value):
    return format(float(value), 'g')

f = plt.figure(figsize=(5.5,5.2))
a = f.add_axes([.15,.615,.80,.305])
b = f.add_axes([.13,.15,.34,.285])
c = f.add_axes([.65,.15,.31,.285])

# (a) Two available-now arms, both admitting all unique fixes.
ys = np.arange(3,-1,-1)
for j,y in enumerate(ys):
    a.plot([summary[wrong,j],summary[replay,j]],[y+.16,y-.16],
           color='0.76',lw=.8,zorder=1)
    for arm,off,col,marker in [(wrong,.16,CORAL,'^'),(replay,-.16,TEAL,'o')]:
        value=summary[arm,j]
        a.plot(value,y+off,marker=marker,ms=5.0 if arm==wrong else 5.7,
               color=col,mec='white',mew=.55,zorder=4)
        a.annotate(dec(value),xy=(value,y+off),xytext=(5,4 if arm==wrong else -2),textcoords='offset points',
                   color=col,fontsize=7.4,ha='left',va='center')
a.set_yticks(ys);a.set_yticklabels(['P50','mean','P90','maximum'],fontsize=7.7)
a.set_ylim(-.56,3.61);a.set_xlim(0,max(summary[wrong].max(),summary[replay].max())*1.20)
a.set_xticks([0,1,2,3,4]);a.tick_params(axis='y',length=0)
a.set_xlabel('horizontal position error (m)',fontsize=8)
a.grid(False);a.grid(axis='x',color='0.86',lw=.4)
a.text(-.14,1.09,'(a)',transform=a.transAxes,fontsize=8,color=INK)
key=[Line2D([],[],color=CORAL,marker='^',ls='none',ms=4.7,label='arrival as epoch'),
     Line2D([],[],color=TEAL,marker='o',ls='none',ms=5.2,
            label='replay, %s s history'%compact(z['history_s'][replay]))]
a.legend(handles=key,loc='lower right',bbox_to_anchor=(1.0,1.02),ncol=2,
         fontsize=7.5,frameon=False,handletextpad=.35,columnspacing=1.8)

f.text(.15,.528,'drop-late: %d/%d fixes admitted; mean %s m; maximum %s m'
       %(int(z['admitted_count'][drop]),int(z['unique_fix_count']),
         dec(summary[drop,1]),dec(summary[drop,3])),fontsize=7.3,color=NEUTRAL_GRAY)
f.text(.15,.492,'rejects observations older than the current processing epoch',fontsize=7.0,color=NEUTRAL_GRAY)

# (b) No measured host-arrival data exist: this distribution is injected.
lat=np.sort(z['delivery_latency_s']);ecdf=np.arange(1,len(lat)+1)/len(lat)
b.step(lat,ecdf,where='post',color=SLATE,lw=1.8,zorder=3)
b.set_xlim(-.04,float(lat[-1])*1.05);b.set_ylim(0,1.05)
b.set_xticks([0,1,2]);b.set_yticks([0,.5,1]);b.set_yticklabels(['0','50','100'])
b.set_xlabel('injected GNSS latency (s)',fontsize=7.5)
b.set_ylabel(r'cumulative fixes (\%)',fontsize=7.5)
b.grid(False);b.grid(axis='y',color='0.87',lw=.4)
b.text(-.19,1.07,'(b)',transform=b.transAxes,fontsize=8,color=INK)
b.annotate('P90 %s s'%dec(z['injected_latency_summary_s'][2]),
            xy=(z['injected_latency_summary_s'][2],.9),xytext=(.85,.47),
            fontsize=7.1,color=SLATE,arrowprops=leader(SLATE,rad=.1))
b.annotate('max %s s'%dec(z['injected_latency_summary_s'][3]),
            xy=(z['injected_latency_summary_s'][3],1),xytext=(1.15,.72),
            fontsize=7.1,color=SLATE,arrowprops=leader(SLATE,rad=-.1))

# (c) Window sweep: source scalar metrics only. Numeric payload is not RSS.
kb=z['peak_numeric_payload_bytes'][sweep]/1024.
admitted=100*(1-z['rejected_by_age_fraction'][sweep])
c.plot(kb,admitted,color=TEAL,lw=1.6,marker='o',ms=4.7,mec='white',mew=.5,zorder=3)
for j,(x,y,i) in enumerate(zip(kb,admitted,sweep)):
    offset=(4,5) if j==0 else ((-3,-12) if j==len(sweep)-1 else (4,-12))
    c.annotate(compact(z['history_s'][i])+' s',xy=(x,y),xytext=offset,
               textcoords='offset points',ha='right' if j==len(sweep)-1 else 'left',
               fontsize=7.1,color=TEAL)
c.set_xlim(0,max(400,float(kb.max())*1.11));c.set_ylim(65,104)
c.set_xticks([0,200,400]);c.set_yticks([70,80,90,100])
c.set_xlabel('peak numeric payload (KiB)',fontsize=7.5)
c.set_ylabel(r'admitted fixes (\%)',fontsize=7.5)
c.grid(False);c.grid(axis='y',color='0.87',lw=.4)
c.text(-.23,1.07,'(c)',transform=c.transAxes,fontsize=8,color=INK)
f.text(.13,.058,'real prepared recording; synthetic GNSS delivery',fontsize=7.1,color=NEUTRAL_GRAY)
f.text(.13,.016,'payload excludes Python overhead, input/output arrays and lifetime audit IDs',fontsize=7.0,color=NEUTRAL_GRAY)

save(f,NAME)

CAPTION = (
    r'Correct timing does not guarantee a smaller error on one recording. '
    r'(a) Arrival-as-epoch and %s s replay both admit all %d post-bootstrap fixes; replay has '
    r'a lower median but higher mean, P90 and maximum. The drop-late note retains its '
    r'adverse outcome and smaller admitted population. (b) Injected GNSS latency, not '
    r'measured device latency. (c) Points label replay horizons: more of the injected '
    r'tail is admitted at a larger numeric-payload cost. Payload includes checkpoints '
    r'and measurements, excluding Python overhead, input/master-grid/output arrays and '
    r'lifetime audit/identity records; it is not resident memory. ULISS S1/TEST\_01 '
    r'provides real prepared 50 Hz sensor values; only arrival times are synthetic. '
    r'Errors use %d common current output epochs over [%s,%s] s in the original '
    r'IMU-relative clock, against a shared retrospectively aligned independent foot '
    r'reference. No series is decimated; no live publication age or deadline is measured.'
    %(compact(z['history_s'][replay]),int(z['unique_fix_count']),int(z['score_n']),
      dec(z['score_start_s'],3),dec(z['score_end_s'],3)))

ALT = (
    'Three panels. The first directly labels P50, mean, P90 and maximum horizontal position '
    'errors for arrival-as-epoch triangles and three-second replay circles. Replay has a '
    'slightly lower median but larger other metrics. A separate note gives the drop-late '
    'admitted-fix count and its mean and maximum error. The second panel is an empirical '
    'cumulative distribution of the injected GNSS latency, with P90 and maximum labelled. '
    'The third connects replay history horizons from a quarter second to three seconds: '
    'admission increases with numeric payload. Each point is labelled by its history. '
    'A footer discloses real prepared sensor data with synthetic delivery and exclusions '
    'from the payload count.')
write_prov(NAME,script=f'book/figures/{NAME}.py',seed=p['seed'],
    data_source={**p['data_source'],'cached_array':str(CACHE.relative_to(CACHE.parents[3])),
                 'cache_sha256':hashlib.sha256(CACHE.read_bytes()).hexdigest(),
                 'producer_provenance':'book/figures/data/10_timing_uliss.prov.json',
                 'span':str(z['span'])},
    params={'figure_label':'fig:md-results','caption_proposal':CAPTION,'alt_text_proposal':ALT,
            'metric_names':metrics,'arm_names':arms,'error_summary_m':summary.tolist(),
            'admitted_count':z['admitted_count'].tolist(),
            'rejected_by_age_count':z['rejected_by_age_count'].tolist(),
            'peak_numeric_payload_bytes':z['peak_numeric_payload_bytes'].tolist(),
            'injected_latency_summary_s':z['injected_latency_summary_s'].tolist(),
            'score_n':int(z['score_n']),'score_start_s':float(z['score_start_s']),
            'score_end_s':float(z['score_end_s']),'plot_decimation':'none',
            'definitions':json.loads(str(z['definitions_json'])),
            'output_interface':json.loads(str(z['output_interface_json']))})
